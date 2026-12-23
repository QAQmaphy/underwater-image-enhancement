"""水下图像质量评估与色彩直方图分析模块.

包含:
- 无参考水下专用指标: UIQM (UICM + UISM + UIConM), UCIQE
- 有参考图像指标: PSNR, SSIM
- RGB 三通道直方图与均值分布统计
"""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from skimage.metrics import peak_signal_noise_ratio, structural_similarity


def _to_rgb_uint8(image_bgr: np.ndarray) -> np.ndarray:
    if image_bgr.ndim == 2:
        image_bgr = cv2.cvtColor(image_bgr, cv2.COLOR_GRAY2BGR)
    elif image_bgr.shape[2] == 4:
        image_bgr = cv2.cvtColor(image_bgr, cv2.COLOR_BGRA2BGR)
    return cv2.cvtColor(np.clip(image_bgr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB)


def _compute_uicm(rgb: np.ndarray) -> float:
    r = rgb[:, :, 0].astype(np.float64)
    g = rgb[:, :, 1].astype(np.float64)
    b = rgb[:, :, 2].astype(np.float64)

    rg = np.sort((r - g).ravel())
    yb = np.sort((0.5 * (r + g) - b).ravel())

    n = rg.size
    if n == 0:
        return 0.0

    k = int(round(0.1 * n))
    if 2 * k < n:
        rg_trim = rg[k : n - k]
        yb_trim = yb[k : n - k]
    else:
        rg_trim = rg
        yb_trim = yb

    mu_rg = float(np.mean(rg_trim))
    mu_yb = float(np.mean(yb_trim))
    var_rg = float(np.mean((rg_trim - mu_rg) ** 2))
    var_yb = float(np.mean((yb_trim - mu_yb) ** 2))

    return float(-0.0268 * np.sqrt(mu_rg**2 + mu_yb**2) + 0.1586 * np.sqrt(var_rg + var_yb))


def _compute_eme(channel: np.ndarray, block_size: int = 8) -> float:
    h, w = channel.shape
    k1 = h // block_size
    k2 = w // block_size
    if k1 == 0 or k2 == 0:
        return 0.0

    cropped = channel[: k1 * block_size, : k2 * block_size].astype(np.float64)
    blocks = cropped.reshape(k1, block_size, k2, block_size).transpose(0, 2, 1, 3)
    b_max = blocks.max(axis=(2, 3))
    b_min = blocks.min(axis=(2, 3))

    valid = (b_max > 0.0) & (b_min > 0.0)
    if not np.any(valid):
        # Fallback with epsilon to keep measure responsive on dark scenes
        ratio = (b_max + 1e-4) / (b_min + 1e-4)
        return float((2.0 / (k1 * k2)) * np.sum(np.log(ratio)))

    ratios = np.ones_like(b_max)
    ratios[valid] = b_max[valid] / (b_min[valid] + 1e-6)
    return float((2.0 / (k1 * k2)) * np.sum(np.log(np.maximum(ratios, 1.0))))


def _compute_uism(rgb: np.ndarray, block_size: int = 8) -> float:
    rgb_f = rgb.astype(np.float64)
    weights = (0.299, 0.587, 0.114)
    uism = 0.0
    for idx, weight in enumerate(weights):
        ch = rgb_f[:, :, idx]
        gx = cv2.Sobel(ch, cv2.CV_64F, 1, 0, ksize=3)
        gy = cv2.Sobel(ch, cv2.CV_64F, 0, 1, ksize=3)
        edge = np.hypot(gx, gy)
        # Normalize Sobel magnitude softly to keep grayscale edge map in [0, 255]
        edge_max = edge.max()
        if edge_max > 1e-6:
            edge = edge / edge_max
        gray_edge = edge * ch
        uism += weight * _compute_eme(gray_edge, block_size=block_size)
    return float(uism)


def _compute_uiconm(rgb: np.ndarray, block_size: int = 8) -> float:
    gray = (
        0.299 * rgb[:, :, 0].astype(np.float64)
        + 0.587 * rgb[:, :, 1].astype(np.float64)
        + 0.114 * rgb[:, :, 2].astype(np.float64)
    )
    h, w = gray.shape
    k1 = h // block_size
    k2 = w // block_size
    if k1 == 0 or k2 == 0:
        return 0.0

    cropped = gray[: k1 * block_size, : k2 * block_size]
    blocks = cropped.reshape(k1, block_size, k2, block_size).transpose(0, 2, 1, 3)
    b_max = blocks.max(axis=(2, 3))
    b_min = blocks.min(axis=(2, 3))

    denom = b_max + b_min
    num = b_max - b_min
    valid = (denom > 1e-6) & (num > 1e-6)
    if not np.any(valid):
        return 0.0

    top = np.zeros_like(b_max)
    top[valid] = num[valid] / denom[valid]
    # Standard logAMEE formulation (alpha = 1)
    log_amee = np.zeros_like(b_max)
    log_amee[valid] = top[valid] * np.log(top[valid] + 1e-8)
    return float((-1.0 / (k1 * k2)) * np.sum(log_amee))


def compute_uiqm_components(image_bgr: np.ndarray) -> dict[str, float]:
    """计算 UIQM 及其三个子项 (UICM, UISM, UIConM)."""
    rgb = _to_rgb_uint8(image_bgr)
    # Downscale very large images proportionally for fast & consistent evaluation
    h, w = rgb.shape[:2]
    max_side = max(h, w)
    if max_side > 1024:
        scale = 1024.0 / max_side
        rgb = cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    uicm = _compute_uicm(rgb)
    uism = _compute_uism(rgb)
    uiconm = _compute_uiconm(rgb)
    uiqm = 0.0282 * uicm + 0.2953 * uism + 3.5753 * uiconm
    return {
        "uiqm": round(float(uiqm), 4),
        "uicm": round(float(uicm), 4),
        "uism": round(float(uism), 4),
        "uiconm": round(float(uiconm), 4),
    }


def compute_uciqe(image_bgr: np.ndarray) -> float:
    """计算水下彩色图像质量评价指标 UCIQE (Yang & Sowmya, TIP 2015)."""
    rgb = _to_rgb_uint8(image_bgr)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float64)

    l_norm = lab[:, :, 0] / 255.0
    a_norm = (lab[:, :, 1] - 128.0) / 128.0
    b_norm = (lab[:, :, 2] - 128.0) / 128.0

    chroma = np.hypot(a_norm, b_norm)
    sigma_c = float(np.std(chroma))

    con_l = float(np.percentile(l_norm, 99) - np.percentile(l_norm, 1))
    sat = chroma / np.sqrt(chroma**2 + l_norm**2 + 1e-6)
    mu_s = float(np.mean(sat))

    uciqe = 0.4680 * sigma_c + 0.2745 * con_l + 0.2576 * mu_s
    return round(float(uciqe), 4)


def compute_reference_metrics(enhanced_bgr: np.ndarray, gt_bgr: np.ndarray) -> dict[str, float]:
    """计算有参考指标 PSNR 与 SSIM."""
    enh_rgb = _to_rgb_uint8(enhanced_bgr)
    gt_rgb = _to_rgb_uint8(gt_bgr)

    if enh_rgb.shape[:2] != gt_rgb.shape[:2]:
        gt_rgb = cv2.resize(gt_rgb, (enh_rgb.shape[1], enh_rgb.shape[0]), interpolation=cv2.INTER_AREA)

    psnr_val = float(peak_signal_noise_ratio(gt_rgb, enh_rgb, data_range=255))
    min_dim = min(enh_rgb.shape[0], enh_rgb.shape[1])
    win_size = min(7, min_dim if min_dim % 2 == 1 else min_dim - 1)
    win_size = max(3, win_size)
    ssim_val = float(
        structural_similarity(gt_rgb, enh_rgb, data_range=255, channel_axis=2, win_size=win_size)
    )
    return {
        "psnr": round(psnr_val, 4),
        "ssim": round(ssim_val, 4),
    }


def compute_rgb_histogram(image_bgr: np.ndarray, bins: int = 64) -> dict[str, Any]:
    """计算归一化 RGB 三通道直方图与均值，供前端 ECharts 可视化."""
    rgb = _to_rgb_uint8(image_bgr)
    total_pixels = float(rgb.shape[0] * rgb.shape[1]) or 1.0

    hist_r = cv2.calcHist([rgb], [0], None, [bins], [0, 256]).ravel() / total_pixels * 100.0
    hist_g = cv2.calcHist([rgb], [1], None, [bins], [0, 256]).ravel() / total_pixels * 100.0
    hist_b = cv2.calcHist([rgb], [2], None, [bins], [0, 256]).ravel() / total_pixels * 100.0

    bin_edges = np.linspace(0, 255, bins, dtype=int).tolist()
    return {
        "bins": bin_edges,
        "r": [round(float(v), 3) for v in hist_r],
        "g": [round(float(v), 3) for v in hist_g],
        "b": [round(float(v), 3) for v in hist_b],
        "mean_r": round(float(np.mean(rgb[:, :, 0])), 2),
        "mean_g": round(float(np.mean(rgb[:, :, 1])), 2),
        "mean_b": round(float(np.mean(rgb[:, :, 2])), 2),
    }


def evaluate_enhancement(
    original_bgr: np.ndarray,
    enhanced_bgr: np.ndarray,
    gt_bgr: np.ndarray | None = None,
) -> dict[str, Any]:
    """一站式计算增强前后的无参考指标、可选有参考指标及 RGB 直方图."""
    uiqm_before = compute_uiqm_components(original_bgr)
    uiqm_after = compute_uiqm_components(enhanced_bgr)
    uciqe_before = compute_uciqe(original_bgr)
    uciqe_after = compute_uciqe(enhanced_bgr)

    result: dict[str, Any] = {
        "uiqm_before": uiqm_before["uiqm"],
        "uiqm_after": uiqm_after["uiqm"],
        "uiqm_delta": round(uiqm_after["uiqm"] - uiqm_before["uiqm"], 4),
        "uiqm_detail_before": uiqm_before,
        "uiqm_detail_after": uiqm_after,
        "uciqe_before": uciqe_before,
        "uciqe_after": uciqe_after,
        "uciqe_delta": round(uciqe_after - uciqe_before, 4),
        "psnr": None,
        "ssim": None,
        "histogram_before": compute_rgb_histogram(original_bgr),
        "histogram_after": compute_rgb_histogram(enhanced_bgr),
    }

    if gt_bgr is not None:
        ref = compute_reference_metrics(enhanced_bgr, gt_bgr)
        result["psnr"] = ref["psnr"]
        result["ssim"] = ref["ssim"]

    return result
