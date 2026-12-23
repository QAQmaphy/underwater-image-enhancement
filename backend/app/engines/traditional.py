"""四种经典传统水下图像增强算法实现.

1. ClaheWhiteBalanceEnhancer (clahe_wb): 红通道补偿 + 灰度世界白平衡 + LAB-CLAHE
2. MsrcrEnhancer (msrcr): 多尺度 Retinex 色彩恢复 (Jobson et al., TIP 1997)
3. UdcpEnhancer (udcp): 水下暗通道先验物理去雾 (Drews Jr. et al., ICCVW 2013)
4. AncutiFusionEnhancer (ancuti_fusion): Ancuti 多尺度金字塔融合 (Ancuti et al., TIP 2018)
"""

from __future__ import annotations

import cv2
import numpy as np

from app.engines.base import AlgorithmInfo, BaseEnhancer, ParamSpec


def _compensate_and_white_balance(
    image_bgr: np.ndarray, red_comp: float = 0.8, blue_comp: float = 0.35
) -> np.ndarray:
    """水下红/蓝通道自适应补偿 + 防过红 Shades-of-Gray 白平衡 (输出 float32 BGR in [0, 1]).

    针对近景自带暖色主体（如近处鱼类、人工补光珊瑚）在传统灰度世界下易产生“红通道过补偿/过红伪影”的问题：
    1. 暖区掩膜保护：对原本已经 R > G 的前景暖色区域自动抑制额外红光叠加；
    2. Shades-of-Gray (Minkowski p=6) 照度估计：兼顾前景高光与全局均值，避免大面积蓝绿背景拉爆全局红增益；
    3. 软膝盖高光增益 + 暖区色彩保护：高亮度段平滑衰减增益，杜绝硬截断导致的荧光红失真。
    """
    img = image_bgr.astype(np.float32) / 255.0
    b, g, r = img[:, :, 0], img[:, :, 1], img[:, :, 2]

    mean_b, mean_g, mean_r = float(b.mean()), float(g.mean()), float(r.mean())

    # 1. 带暖区保护的水下红/蓝通道补偿
    warm_mask = np.clip((r - g) * 4.0, 0.0, 1.0)
    warm_suppress = 1.0 - warm_mask
    r_c = r + red_comp * max(mean_g - mean_r, 0.0) * (1.0 - r) * g * warm_suppress
    b_c = b + blue_comp * max(mean_g - mean_b, 0.0) * (1.0 - b) * g

    comp = np.stack([np.clip(b_c, 0.0, 1.0), g, np.clip(r_c, 0.0, 1.0)], axis=2)

    # 2. Shades-of-Gray (p=6) 与均值混合白平衡
    p = 6.0
    norms = np.power(np.mean(np.power(comp + 1e-6, p), axis=(0, 1)), 1.0 / p)
    means = comp.reshape(-1, 3).mean(axis=0) + 1e-6
    illum = 0.82 * norms + 0.18 * means
    target = float(illum.mean())
    gains = np.clip(target / illum, 0.72, 1.85)

    # 3. 软膝盖高光增益 + 暖区过饱和保护
    wb = np.empty_like(comp)
    for c in range(3):
        g_c = float(gains[c])
        ch = comp[:, :, c]
        if g_c > 1.0:
            boosted = ch * (1.0 + (g_c - 1.0) * np.power(1.0 - ch, 0.55))
        else:
            boosted = ch * g_c
        wb[:, :, c] = np.clip(
            boosted * (1.0 - 0.65 * warm_mask) + comp[:, :, c] * (0.65 * warm_mask),
            0.0,
            1.0,
        )

    # 4. 使用三通道共享的全局百分位做温和对比度拉伸，保留校准后的自然色彩比例
    lo, hi = np.percentile(wb, [0.5, 99.5])
    if hi - lo > 1e-4:
        return np.clip((wb - lo) / (hi - lo), 0.0, 1.0)
    return wb


def _simplest_color_balance(img_f: np.ndarray, clip_percent: float = 1.5) -> np.ndarray:
    """逐通道百分位线性拉伸（Simplest Color Balance）."""
    out = np.empty_like(img_f, dtype=np.float32)
    low_p = max(0.0, min(15.0, float(clip_percent)))
    high_p = 100.0 - low_p
    for c in range(3):
        ch = img_f[:, :, c]
        lo, hi = np.percentile(ch, [low_p, high_p])
        if hi - lo > 1e-5:
            out[:, :, c] = np.clip((ch - lo) / (hi - lo), 0.0, 1.0)
        else:
            out[:, :, c] = np.clip(ch, 0.0, 1.0)
    return out


def _guided_filter(guide: np.ndarray, src: np.ndarray, radius: int, eps: float) -> np.ndarray:
    """快速引导滤波 (He et al.)，用于平滑透射率图边缘消除光晕."""
    ksize = (2 * radius + 1, 2 * radius + 1)
    mean_i = cv2.boxFilter(guide, cv2.CV_32F, ksize)
    mean_p = cv2.boxFilter(src, cv2.CV_32F, ksize)
    mean_ip = cv2.boxFilter(guide * src, cv2.CV_32F, ksize)
    cov_ip = mean_ip - mean_i * mean_p

    mean_ii = cv2.boxFilter(guide * guide, cv2.CV_32F, ksize)
    var_i = mean_ii - mean_i * mean_i

    a = cov_ip / (var_i + eps)
    b = mean_p - a * mean_i

    mean_a = cv2.boxFilter(a, cv2.CV_32F, ksize)
    mean_b = cv2.boxFilter(b, cv2.CV_32F, ksize)
    return mean_a * guide + mean_b


class ClaheWhiteBalanceEnhancer(BaseEnhancer):
    info = AlgorithmInfo(
        code="clahe_wb",
        name="红通道补偿 + LAB-CLAHE",
        english_name="Red-Comp WB + LAB-CLAHE",
        category="traditional",
        subcategory="空域色彩校正与自适应直方图均衡",
        description="先利用绿通道信息补偿水下衰减的红光并做白平衡，再在 CIELAB 亮度通道执行限制对比度自适应直方图均衡化（CLAHE），速度快、直观稳定，适合实时视频与快速预览。",
        principle="步骤：① 红通道补偿 R_c = R + α(Ḡ-R̄)(1-R)G；② 改进灰度世界白平衡消除蓝绿偏色；③ RGB→LAB，仅对亮度 L 通道执行分块 CLAHE 提升局部对比度，避免色相偏移。",
        available=True,
        recommended_for_video=True,
        params=[
            ParamSpec(
                name="red_comp",
                label="红通道补偿系数",
                type="float",
                min=0.0,
                max=1.5,
                step=0.1,
                default=0.8,
                description="控制借助绿通道回补红光的强度，深蓝/深绿偏色图可适当调高",
            ),
            ParamSpec(
                name="clip_limit",
                label="CLAHE 对比度上限",
                type="float",
                min=1.0,
                max=6.0,
                step=0.2,
                default=2.2,
                description="限制局部直方图拉伸幅度，越高对比度越强，但过大可能放大水体噪点",
            ),
            ParamSpec(
                name="tile_size",
                label="分块网格大小",
                type="int",
                min=4,
                max=16,
                step=2,
                default=8,
                description="CLAHE 局部直方图统计的网格划分数（N×N）",
            ),
        ],
    )

    def _process(self, image_bgr: np.ndarray, params: dict[str, float | int]) -> np.ndarray:
        red_comp = float(params["red_comp"])
        clip_limit = float(params["clip_limit"])
        tile_size = int(params["tile_size"])

        wb_bgr = (_compensate_and_white_balance(image_bgr, red_comp=red_comp) * 255.0).astype(
            np.uint8
        )
        lab = cv2.cvtColor(wb_bgr, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)

        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_size, tile_size))
        l_eq = clahe.apply(l_ch)

        merged = cv2.merge([l_eq, a_ch, b_ch])
        return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


class MsrcrEnhancer(BaseEnhancer):
    info = AlgorithmInfo(
        code="msrcr",
        name="MSRCR 多尺度 Retinex",
        english_name="Multi-Scale Retinex with Color Restoration",
        category="traditional",
        subcategory="光照-反射分离理论",
        description="基于人类视觉色彩恒常性理论，通过小、中、大三个高斯尺度估计并剥离水下偏色光照，再结合色彩恢复因子重构自然色彩，对低光照、严重偏色场景提升明显。",
        principle="将图像建模为 I(x)=L(x)·R(x)，在对数域用多尺度高斯滤波估计照度 L(x) 并相减得到反射分量 R_MSR，乘以色彩恢复因子 C_c(x) 后经动态范围截断拉伸输出。",
        available=True,
        recommended_for_video=False,
        params=[
            ParamSpec(
                name="color_gain",
                label="色彩恢复强度",
                type="float",
                min=0.4,
                max=2.0,
                step=0.1,
                default=1.0,
                description="调节色彩恢复因子权重，过高可能使画面偏艳",
            ),
            ParamSpec(
                name="clip_percent",
                label="动态范围截断比例 (%)",
                type="float",
                min=0.2,
                max=5.0,
                step=0.2,
                default=1.5,
                description="两端极值截断百分比，提高该值可增强整体反差",
            ),
            ParamSpec(
                name="sigma_scale",
                label="光照估计尺度倍率",
                type="float",
                min=0.5,
                max=2.0,
                step=0.1,
                default=1.0,
                description="同步缩放多尺度高斯核半径（基准 15 / 80 / 200）",
            ),
        ],
    )

    def _process(self, image_bgr: np.ndarray, params: dict[str, float | int]) -> np.ndarray:
        color_gain = float(params["color_gain"])
        clip_percent = float(params["clip_percent"])
        sigma_scale = float(params["sigma_scale"])

        img_f = image_bgr.astype(np.float32) + 1.0
        log_img = np.log(img_f)

        sigmas = [15.0 * sigma_scale, 80.0 * sigma_scale, 200.0 * sigma_scale]
        h, w = img_f.shape[:2]
        msr = np.zeros_like(img_f, dtype=np.float32)
        for sigma in sigmas:
            # 大尺度高斯照度分量在降采样图上估计再双线性插值回原尺寸，加速 ~15x 且视觉一致
            if sigma >= 40.0 and min(h, w) >= 128:
                ds = 4
                small = cv2.resize(img_f, (max(8, w // ds), max(8, h // ds)), interpolation=cv2.INTER_AREA)
                blur_small = cv2.GaussianBlur(small, (0, 0), sigmaX=sigma / ds, sigmaY=sigma / ds)
                blur = cv2.resize(blur_small, (w, h), interpolation=cv2.INTER_LINEAR)
            else:
                blur = cv2.GaussianBlur(img_f, (0, 0), sigmaX=sigma, sigmaY=sigma)
            msr += (log_img - np.log(blur + 1.0)) / len(sigmas)

        # Color Restoration Factor
        channel_sum = np.sum(img_f, axis=2, keepdims=True)
        crf = color_gain * (np.log(125.0 * img_f) - np.log(channel_sum))
        msrcr = crf * msr

        balanced = _simplest_color_balance(msrcr, clip_percent=clip_percent)
        return (balanced * 255.0).astype(np.uint8)


class UdcpEnhancer(BaseEnhancer):
    info = AlgorithmInfo(
        code="udcp",
        name="UDCP 水下暗通道去雾",
        english_name="Underwater Dark Channel Prior",
        category="traditional",
        subcategory="水下物理成像模型复原",
        description="针对水下红光严重衰减导致传统陆地暗通道失效的问题，仅利用蓝、绿双通道估计水下暗通道、背景光与透射率，并用引导滤波精细去雾复原。",
        principle="基于水下成像公式 I(x)=J(x)t(x)+A(1-t(x))，由蓝绿双通道求暗通道估测水体背景光 A 与透射率 t(x)，经引导滤波去光晕后反解清晰辐射图 J(x) 并做色彩均衡。",
        available=True,
        recommended_for_video=False,
        params=[
            ParamSpec(
                name="patch_size",
                label="暗通道窗口大小",
                type="int",
                min=5,
                max=25,
                step=2,
                default=15,
                description="局部最小值滤波窗口尺寸，越大透射率越平滑",
            ),
            ParamSpec(
                name="omega",
                label="去雾强度 ω",
                type="float",
                min=0.4,
                max=0.98,
                step=0.05,
                default=0.85,
                description="控制保留少量自然景深或彻底去除水体后向散射雾气",
            ),
            ParamSpec(
                name="t0",
                label="最小透射率下限 t₀",
                type="float",
                min=0.1,
                max=0.45,
                step=0.02,
                default=0.18,
                description="防止远景极暗区透射率趋零导致噪声与色彩过冲",
            ),
        ],
    )

    def _process(self, image_bgr: np.ndarray, params: dict[str, float | int]) -> np.ndarray:
        patch_size = int(params["patch_size"])
        if patch_size % 2 == 0:
            patch_size += 1
        omega = float(params["omega"])
        t0 = float(params["t0"])

        # 先做轻微红通道预处理避免复原后极端偏暗
        img = image_bgr.astype(np.float32) / 255.0
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (patch_size, patch_size))

        # UDCP 核心：仅使用 B(0) 和 G(1) 两个水下穿透较强的通道计算暗通道
        bg_min = np.minimum(img[:, :, 0], img[:, :, 1])
        dark_channel = cv2.erode(bg_min, kernel)

        # 估计背景光 A：在暗通道最亮的前 0.5% 像素中，筛选“蓝绿占比最高”的水体背景区域（避开前景亮沙/白物体）
        num_pixels = dark_channel.size
        top_k = max(10, int(num_pixels * 0.005))
        flat_dark = dark_channel.ravel()
        top_indices = np.argpartition(flat_dark, -top_k)[-top_k:]
        flat_img = img.reshape(-1, 3)
        cand = flat_img[top_indices]
        # 水体背景光特征：蓝绿亮度高且红通道相对较弱
        water_score = 0.5 * (cand[:, 0] + cand[:, 1]) - 0.6 * cand[:, 2]
        best_n = max(1, len(cand) // 5)
        best_idx = np.argpartition(water_score, -best_n)[-best_n:]
        airlight = np.mean(cand[best_idx], axis=0)
        airlight = np.clip(airlight, 0.08, 0.92)
        # 物理约束：水体散射背景光红分量通常不高于蓝绿均值，防止过度减红导致暗区裁零
        airlight[2] = min(airlight[2], float(0.5 * (airlight[0] + airlight[1])) * 0.85)

        # 估计粗透射率（同样基于蓝绿双通道）
        norm_b = img[:, :, 0] / max(float(airlight[0]), 0.1)
        norm_g = img[:, :, 1] / max(float(airlight[1]), 0.1)
        raw_t = 1.0 - omega * cv2.erode(np.minimum(norm_b, norm_g), kernel)

        # 引导滤波精细化透射率，避免物体边缘白边/光晕
        guide = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        refined_t = _guided_filter(guide, raw_t.astype(np.float32), radius=24, eps=1e-3)
        t_bg = np.clip(refined_t, t0, 1.0)
        # 波长衰减比例校正：红通道衰减更快，透射率略低于蓝绿通道
        t_channels = [t_bg, t_bg, np.clip(np.power(t_bg, 1.35), t0, 1.0)]

        # 物理逆向复原 J(x) = (I(x) - A) / t_c(x) + A
        recovered = np.empty_like(img)
        for c in range(3):
            recovered[:, :, c] = (img[:, :, c] - airlight[c]) / t_channels[c] + airlight[c]
        recovered = np.clip(recovered, 0.0, 1.0)

        # 去雾后做温和亮度补偿（去散射会降低整体均值）+ 水下白平衡校正色温
        recovered = np.power(np.clip(recovered, 1e-6, 1.0), 0.85)
        balanced = _compensate_and_white_balance(
            (recovered * 255.0).astype(np.uint8), red_comp=0.9, blue_comp=0.30
        )
        return (balanced * 255.0).astype(np.uint8)


class AncutiFusionEnhancer(BaseEnhancer):
    info = AlgorithmInfo(
        code="ancuti_fusion",
        name="Ancuti 多尺度金字塔融合",
        english_name="Ancuti Multi-Scale Pyramid Fusion",
        category="traditional",
        subcategory="多派生图像权重与金字塔融合（推荐主力）",
        description="经典顶刊（IEEE TIP 2018）水下传统王牌方案：将水下白平衡结果同时派生为“Gamma 暗部提亮图”和“细节锐化图”，结合对比度/显著性/饱和度三类感知权重进行拉普拉斯金字塔无缝融合，综合画质最为均衡自然。",
        principle="步骤：① 红/蓝通道补偿白平衡；② 派生 Gamma 校正图与反锐化掩模锐化图；③ 计算拉普拉斯对比度、LAB 显著性与饱和度权重图并归一化；④ 多层高斯/拉普拉斯金字塔逐层融合重建。",
        available=True,
        recommended_for_video=True,
        params=[
            ParamSpec(
                name="red_comp",
                label="红通道补偿系数",
                type="float",
                min=0.0,
                max=1.5,
                step=0.1,
                default=0.9,
                description="水下红光补偿力度，偏蓝偏绿较重时建议 0.8~1.2",
            ),
            ParamSpec(
                name="gamma",
                label="Gamma 校正系数",
                type="float",
                min=0.6,
                max=2.2,
                step=0.1,
                default=1.15,
                description="第一路派生图的 Gamma 指数，调低可提亮暗部，调高可加深层次",
            ),
            ParamSpec(
                name="sharpen_weight",
                label="边缘锐化强度",
                type="float",
                min=0.3,
                max=2.0,
                step=0.1,
                default=1.0,
                description="第二路派生图的细节增强权重，越高珊瑚与纹理越锐利",
            ),
            ParamSpec(
                name="pyramid_levels",
                label="金字塔融合层数",
                type="int",
                min=3,
                max=6,
                step=1,
                default=5,
                description="多尺度金字塔深度，层数越多过渡越自然无光晕",
            ),
        ],
    )

    @staticmethod
    def _compute_weights(img_bgr_f: np.ndarray) -> np.ndarray:
        """计算单张派生图的综合感知权重 (Laplacian对比度 + Saliency显著性 + Saturation饱和度)."""
        img_u8 = (np.clip(img_bgr_f, 0.0, 1.0) * 255.0).astype(np.uint8)
        lab = cv2.cvtColor(img_u8, cv2.COLOR_BGR2LAB).astype(np.float32) / 255.0
        l_ch = lab[:, :, 0]

        # 1. Laplacian Contrast Weight
        w_lap = np.abs(cv2.Laplacian(l_ch, cv2.CV_32F, ksize=3))

        # 2. Saliency Weight (Achanta method in LAB)
        blur_lab = cv2.GaussianBlur(lab, (5, 5), 0)
        mean_lab = lab.reshape(-1, 3).mean(axis=0).reshape(1, 1, 3)
        w_sal = np.linalg.norm(blur_lab - mean_lab, axis=2)

        # 3. Saturation Weight
        mean_rgb = img_bgr_f.mean(axis=2, keepdims=True)
        w_sat = np.sqrt(np.mean((img_bgr_f - mean_rgb) ** 2, axis=2))

        return w_lap + w_sal + w_sat + 0.1

    @staticmethod
    def _pyramid_fuse(
        img1: np.ndarray,
        img2: np.ndarray,
        w1: np.ndarray,
        w2: np.ndarray,
        levels: int,
    ) -> np.ndarray:
        h, w = img1.shape[:2]
        max_levels = int(np.floor(np.log2(max(min(h, w), 8)))) - 1
        levels = max(2, min(levels, max_levels))

        # Weight Gaussian pyramids
        gp_w1 = [w1.astype(np.float32)]
        gp_w2 = [w2.astype(np.float32)]
        gp_i1 = [img1.astype(np.float32)]
        gp_i2 = [img2.astype(np.float32)]
        for _ in range(levels - 1):
            gp_w1.append(cv2.pyrDown(gp_w1[-1]))
            gp_w2.append(cv2.pyrDown(gp_w2[-1]))
            gp_i1.append(cv2.pyrDown(gp_i1[-1]))
            gp_i2.append(cv2.pyrDown(gp_i2[-1]))

        # Image Laplacian pyramids
        lp_i1 = [gp_i1[-1]]
        lp_i2 = [gp_i2[-1]]
        for idx in range(levels - 1, 0, -1):
            target_size = (gp_i1[idx - 1].shape[1], gp_i1[idx - 1].shape[0])
            up1 = cv2.pyrUp(gp_i1[idx], dstsize=target_size)
            up2 = cv2.pyrUp(gp_i2[idx], dstsize=target_size)
            lp_i1.append(gp_i1[idx - 1] - up1)
            lp_i2.append(gp_i2[idx - 1] - up2)

        # Blend from coarsest to finest
        blended_pyr = []
        for idx in range(levels):
            weight_idx = levels - 1 - idx
            gw1 = gp_w1[weight_idx][:, :, None]
            gw2 = gp_w2[weight_idx][:, :, None]
            blended_pyr.append(gw1 * lp_i1[idx] + gw2 * lp_i2[idx])

        reconstructed = blended_pyr[0]
        for idx in range(1, levels):
            target_size = (blended_pyr[idx].shape[1], blended_pyr[idx].shape[0])
            reconstructed = cv2.pyrUp(reconstructed, dstsize=target_size) + blended_pyr[idx]

        return np.clip(reconstructed, 0.0, 1.0)

    def _process(self, image_bgr: np.ndarray, params: dict[str, float | int]) -> np.ndarray:
        red_comp = float(params["red_comp"])
        gamma = float(params["gamma"])
        sharpen_weight = float(params["sharpen_weight"])
        levels = int(params["pyramid_levels"])

        wb = _compensate_and_white_balance(image_bgr, red_comp=red_comp, blue_comp=0.35)

        # Input 1: Gamma-corrected image
        input1 = np.power(np.clip(wb, 1e-6, 1.0), gamma).astype(np.float32)

        # Input 2: Normalized unsharp-masked image
        blur = cv2.GaussianBlur(wb, (0, 0), sigmaX=3.0)
        detail = wb - blur
        input2 = np.clip(wb + sharpen_weight * detail, 0.0, 1.0).astype(np.float32)

        w1_raw = self._compute_weights(input1)
        w2_raw = self._compute_weights(input2)
        w_sum = w1_raw + w2_raw + 1e-6
        w1 = w1_raw / w_sum
        w2 = w2_raw / w_sum

        fused = self._pyramid_fuse(input1, input2, w1, w2, levels=levels)
        return (fused * 255.0).astype(np.uint8)
