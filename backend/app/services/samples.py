"""内置典型水下测试样例生成器（基于真实 Jaffe-McGlamery 水下光学退化模型）.

生成 4 种典型水下退化场景图片（同时保留对应清晰真值 GT 便于展示 PSNR/SSIM 有参考评估）
以及 1 段 3 秒水下演示短视频，确保首次启动即可零门槛体验全部功能。
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from app.core.config import PROJECT_ROOT, settings


REAL_UIEB_SAMPLE_MAP: dict[str, str] = {
    "reef_blue_cast": "UIEB_633.png",
    "coastal_green_kelp": "UIEB_447.png",
    "hazy_seabed_rocks": "UIEB_139.png",
    "deep_lowlight_fish": "UIEB_333.png",
}


@dataclass(frozen=True)
class SampleSpec:
    id: str
    name: str
    scene_type: str
    description: str
    beta_bgr: tuple[float, float, float]
    airlight_bgr: tuple[float, float, float]
    brightness_scale: float
    seed: int


SAMPLE_SPECS: list[SampleSpec] = [
    SampleSpec(
        id="reef_blue_cast",
        name="深海扇形珊瑚（UIEB 真实蓝偏）",
        scene_type="蓝偏退化",
        description="真实 UIEB 测试样本：深海环境红光剧烈衰减，整图呈深蓝色偏，配套专家参考真值 GT。",
        beta_bgr=(0.32, 0.52, 1.85),
        airlight_bgr=(0.76, 0.44, 0.10),
        brightness_scale=0.92,
        seed=101,
    ),
    SampleSpec(
        id="coastal_green_kelp",
        name="海底雕像与潜水员（UIEB 真实绿偏）",
        scene_type="绿偏退化",
        description="真实 UIEB 经典样本：近岸富藻水体导致红蓝衰减、画面明显绿偏，配套专家参考真值 GT。",
        beta_bgr=(0.95, 0.36, 1.70),
        airlight_bgr=(0.34, 0.62, 0.16),
        brightness_scale=0.90,
        seed=202,
    ),
    SampleSpec(
        id="hazy_seabed_rocks",
        name="近岸浑浊礁石（UIEB 高散射雾化）",
        scene_type="高散射雾化",
        description="真实 UIEB 测试样本：悬浮颗粒后向散射导致画面发灰雾化、低对比度，配套专家参考真值 GT。",
        beta_bgr=(1.10, 1.18, 1.95),
        airlight_bgr=(0.66, 0.64, 0.36),
        brightness_scale=0.95,
        seed=303,
    ),
    SampleSpec(
        id="deep_lowlight_fish",
        name="深水暗光潜水（UIEB 低照度偏青）",
        scene_type="低照度退化",
        description="真实 UIEB 测试样本：深水弱光照并带有强蓝青偏色，暗部纹理难以辨认，配套专家参考真值 GT。",
        beta_bgr=(0.45, 0.60, 1.75),
        airlight_bgr=(0.46, 0.36, 0.10),
        brightness_scale=0.58,
        seed=404,
    ),
]


def _smooth_noise(h: int, w: int, scale: int, rng: np.random.Generator) -> np.ndarray:
    small_h = max(2, h // scale)
    small_w = max(2, w // scale)
    grid = rng.random((small_h, small_w)).astype(np.float32)
    return cv2.resize(grid, (w, h), interpolation=cv2.INTER_CUBIC)


def _draw_fish(
    canvas: np.ndarray,
    depth: np.ndarray,
    cx: int,
    cy: int,
    scale: float,
    body_bgr: tuple[int, int, int],
    stripe_bgr: tuple[int, int, int],
    fish_depth: float,
    flip: bool = False,
) -> None:
    direction = -1 if flip else 1
    rx = int(round(36 * scale))
    ry = int(round(17 * scale))
    mask = np.zeros(canvas.shape[:2], dtype=np.uint8)

    # Fish body
    cv2.ellipse(mask, (cx, cy), (rx, ry), 0, 0, 360, 255, -1)
    # Tail fin
    tail_x = cx - direction * int(rx * 0.85)
    tail_pts = np.array(
        [
            [tail_x, cy],
            [tail_x - direction * int(22 * scale), cy - int(18 * scale)],
            [tail_x - direction * int(17 * scale), cy],
            [tail_x - direction * int(22 * scale), cy + int(18 * scale)],
        ],
        dtype=np.int32,
    )
    cv2.fillPoly(mask, [tail_pts], 255)
    # Dorsal fin
    fin_pts = np.array(
        [
            [cx - direction * int(10 * scale), cy - int(ry * 0.7)],
            [cx + direction * int(4 * scale), cy - int(ry * 1.45)],
            [cx + direction * int(16 * scale), cy - int(ry * 0.6)],
        ],
        dtype=np.int32,
    )
    cv2.fillPoly(mask, [fin_pts], 255)

    # Base color + subtle vertical shading
    yy, _ = np.indices(canvas.shape[:2])
    shade = np.clip(1.08 - 0.35 * ((yy - (cy - ry)) / max(2.0 * ry, 1.0)), 0.65, 1.15)
    for c in range(3):
        ch = canvas[:, :, c].astype(np.float32)
        ch[mask > 0] = np.clip(body_bgr[c] * shade[mask > 0], 0, 255)
        canvas[:, :, c] = ch.astype(np.uint8)

    # Stripes
    for offset in (-0.35, 0.05, 0.42):
        sx = cx + direction * int(rx * offset)
        sw = max(2, int(4.5 * scale))
        stripe_mask = np.zeros_like(mask)
        cv2.rectangle(stripe_mask, (sx - sw, cy - ry), (sx + sw, cy + ry), 255, -1)
        both = (stripe_mask > 0) & (mask > 0)
        canvas[both] = stripe_bgr

    # Eye
    ex = cx + direction * int(rx * 0.58)
    ey = cy - int(ry * 0.2)
    cv2.circle(canvas, (ex, ey), max(2, int(4 * scale)), (245, 245, 245), -1)
    cv2.circle(canvas, (ex + direction, ey), max(1, int(2 * scale)), (20, 20, 25), -1)

    depth[mask > 0] = np.minimum(depth[mask > 0], fish_depth)


def _draw_coral_branch(
    canvas: np.ndarray,
    depth: np.ndarray,
    x0: int,
    y0: int,
    angle: float,
    length: float,
    thickness: int,
    color_bgr: tuple[int, int, int],
    coral_depth: float,
    rng: np.random.Generator,
    level: int = 0,
) -> None:
    if level > 4 or length < 10:
        return
    x1 = int(round(x0 + np.cos(angle) * length))
    y1 = int(round(y0 - np.sin(angle) * length))
    c_mod = tuple(int(np.clip(v * (0.85 + 0.06 * level), 0, 255)) for v in color_bgr)
    cv2.line(canvas, (x0, y0), (x1, y1), c_mod, thickness, lineType=cv2.LINE_AA)
    cv2.line(depth, (x0, y0), (x1, y1), coral_depth, thickness + 2)
    if level >= 3:
        cv2.circle(canvas, (x1, y1), max(3, thickness + 2), c_mod, -1, lineType=cv2.LINE_AA)

    for sign in (-1, 1):
        delta = sign * float(rng.uniform(0.32, 0.62))
        _draw_coral_branch(
            canvas,
            depth,
            x1,
            y1,
            angle + delta,
            length * float(rng.uniform(0.66, 0.78)),
            max(2, thickness - 2),
            color_bgr,
            coral_depth,
            rng,
            level + 1,
        )


def _generate_clean_scene(
    h: int, w: int, seed: int, frame_shift: float = 0.0
) -> tuple[np.ndarray, np.ndarray]:
    """构建细节丰富、色彩鲜明的清晰海底真值场景与深度图 d(x) in [0.25, 1.5]."""
    rng = np.random.default_rng(seed)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    yn = yy / float(h)
    xn = xx / float(w)

    # Clear sunlit water backdrop with caustic light rays
    bg = np.zeros((h, w, 3), dtype=np.float32)
    bg[:, :, 0] = 220 - 85 * yn  # B
    bg[:, :, 1] = 195 - 60 * yn  # G
    bg[:, :, 2] = 110 - 35 * yn  # R

    # Volumetric sunbeams from top
    ray_pattern = (
        0.5
        + 0.5
        * np.sin(14.0 * xn + 4.0 * yn + frame_shift * 0.4)
        * np.cos(9.0 * xn - 2.5 * yn)
    )
    ray_mask = np.clip(1.0 - 1.35 * yn, 0.0, 1.0) ** 1.4
    bg += (ray_pattern * ray_mask * 42.0)[:, :, None]

    # Depth map: far background top -> nearer sandy bottom
    depth = (1.45 - 0.95 * yn).astype(np.float32)

    # Sandy seabed with ripples & fine gravel texture
    sand_line = (0.67 + 0.05 * np.sin(xn * 5.2 + seed) + 0.025 * np.cos(xn * 12.0)) * h
    sand_mask = yy >= sand_line
    n_coarse = _smooth_noise(h, w, 28, rng)
    n_fine = _smooth_noise(h, w, 6, rng)
    ripple = 0.5 + 0.5 * np.sin(yn * 55.0 + n_coarse * 4.0)
    caustic = np.clip(np.sin(xn * 28.0 + yn * 18.0 + frame_shift) * np.cos(xn * 19.0 - yn * 24.0), 0, 1)

    sand_b = 140 + 40 * ripple + 22 * n_fine + 25 * caustic
    sand_g = 185 + 38 * ripple + 20 * n_fine + 25 * caustic
    sand_r = 212 + 32 * ripple + 18 * n_fine + 22 * caustic
    bg[:, :, 0][sand_mask] = sand_b[sand_mask]
    bg[:, :, 1][sand_mask] = sand_g[sand_mask]
    bg[:, :, 2][sand_mask] = sand_r[sand_mask]
    depth[sand_mask] = 0.72 - 0.42 * ((yy[sand_mask] - sand_line[sand_mask]) / max(h * 0.35, 1.0))

    canvas = np.clip(bg, 0, 255).astype(np.uint8)

    # Background reef rocks (textured)
    for rx_f, ry_f, rw_f, rh_f, rock_d in (
        (0.18, 0.72, 0.22, 0.16, 0.65),
        (0.78, 0.70, 0.26, 0.18, 0.60),
        (0.48, 0.76, 0.18, 0.12, 0.55),
    ):
        rock_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.ellipse(
            rock_mask,
            (int(w * rx_f), int(h * ry_f)),
            (int(w * rw_f), int(h * rh_f)),
            0,
            180,
            360,
            255,
            -1,
        )
        rock_tex = (0.65 + 0.55 * n_coarse + 0.25 * n_fine)
        for c, base_val in enumerate((95, 112, 130)):
            ch = canvas[:, :, c].astype(np.float32)
            ch[rock_mask > 0] = np.clip(base_val * rock_tex[rock_mask > 0], 0, 255)
            canvas[:, :, c] = ch.astype(np.uint8)
        depth[rock_mask > 0] = np.minimum(depth[rock_mask > 0], rock_d)

    # Vibrant multi-colored corals (red, orange, magenta, warm yellow)
    coral_configs = [
        (int(w * 0.16), int(h * 0.75), np.pi / 2, h * 0.16, 9, (52, 72, 232), 0.46),
        (int(w * 0.30), int(h * 0.80), np.pi / 2 + 0.1, h * 0.14, 8, (40, 148, 245), 0.42),
        (int(w * 0.74), int(h * 0.78), np.pi / 2 - 0.08, h * 0.17, 9, (142, 65, 228), 0.44),
        (int(w * 0.86), int(h * 0.84), np.pi / 2 + 0.05, h * 0.13, 7, (45, 205, 240), 0.38),
        (int(w * 0.53), int(h * 0.84), np.pi / 2, h * 0.11, 7, (60, 185, 95), 0.40),
    ]
    for x0, y0, ang, length, thick, col, cd in coral_configs:
        _draw_coral_branch(canvas, depth, x0, y0, ang, length, thick, col, cd, rng)

    # Swimming colorful reef fish (animated by frame_shift if video)
    shift_px = int(round(frame_shift * 26.0))
    fish_list = [
        ((int(w * 0.36) + shift_px) % (w + 80) - 40, int(h * 0.38), 1.25, (30, 128, 248), (245, 245, 245), 0.45, False),
        ((int(w * 0.62) - shift_px) % (w + 80) - 40, int(h * 0.30), 1.05, (40, 215, 248), (45, 55, 85), 0.52, True),
        ((int(w * 0.50) + int(shift_px * 0.7)) % (w + 80) - 40, int(h * 0.52), 0.95, (65, 78, 238), (235, 240, 245), 0.40, False),
        ((int(w * 0.22) - int(shift_px * 0.6)) % (w + 80) - 40, int(h * 0.26), 0.78, (185, 145, 240), (245, 245, 245), 0.68, True),
        ((int(w * 0.78) + int(shift_px * 0.85)) % (w + 80) - 40, int(h * 0.46), 0.88, (55, 190, 245), (30, 50, 120), 0.56, False),
    ]
    for cx, cy, sc, b_col, s_col, fd, flp in fish_list:
        _draw_fish(canvas, depth, cx, cy, sc, b_col, s_col, fd, flip=flp)

    # Subtle rising air bubbles
    for _ in range(18):
        bx = int(rng.integers(int(w * 0.08), int(w * 0.92)))
        by = (int(rng.integers(int(h * 0.08), int(h * 0.68))) - int(frame_shift * 18)) % int(h * 0.72)
        br = int(rng.integers(2, 6))
        cv2.circle(canvas, (bx, by), br, (245, 245, 245), 1, lineType=cv2.LINE_AA)

    canvas = cv2.GaussianBlur(canvas, (3, 3), 0.5)
    return canvas, np.clip(depth, 0.2, 1.6)


def _apply_underwater_degradation(
    clean_bgr: np.ndarray,
    depth: np.ndarray,
    spec: SampleSpec,
) -> np.ndarray:
    """应用 Jaffe-McGlamery 水下光学成像物理退化模型: I_c = J_c * t_c + A_c * (1 - t_c)."""
    clean_f = (clean_bgr.astype(np.float32) / 255.0) * spec.brightness_scale
    degraded = np.empty_like(clean_f)
    for c in range(3):
        t_c = np.exp(-spec.beta_bgr[c] * depth)
        degraded[:, :, c] = clean_f[:, :, c] * t_c + spec.airlight_bgr[c] * (1.0 - t_c)

    # Mild underwater particulate blur + sensor noise
    degraded = cv2.GaussianBlur(degraded, (3, 3), 0.6)
    rng = np.random.default_rng(spec.seed + 999)
    noise = rng.normal(0.0, 0.008, size=degraded.shape).astype(np.float32)
    degraded = np.clip(degraded + noise, 0.0, 1.0)
    return (degraded * 255.0).astype(np.uint8)


def _copy_resized_sample(src: Path, dst: Path, max_width: int = 960) -> None:
    img = cv2.imread(str(src), cv2.IMREAD_COLOR)
    if img is None:
        return
    h, w = img.shape[:2]
    if w > max_width:
        scale = max_width / float(w)
        img = cv2.resize(img, (max_width, max(1, int(round(h * scale)))), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(dst), img)


def ensure_sample_assets() -> None:
    """确保内置 4 组典型水下测试样例图与 1 段演示短视频已生成.

    若项目目录下存在真实 UIEB_T90 数据集，则优先使用其中的代表性真实水下图像与真值 GT。
    """
    settings.samples_dir.mkdir(parents=True, exist_ok=True)
    seed_dir = PROJECT_ROOT / "sample_seed"
    uieb_raw_dir = PROJECT_ROOT / "datasets" / "UIEB_T90" / "raw"
    uieb_gt_dir = PROJECT_ROOT / "datasets" / "UIEB_T90" / "gt"

    for spec in SAMPLE_SPECS:
        raw_path = settings.samples_dir / f"{spec.id}.png"
        gt_path = settings.samples_dir / f"{spec.id}_gt.png"
        if not raw_path.exists() or not gt_path.exists():
            seed_raw = seed_dir / f"{spec.id}.png"
            seed_gt = seed_dir / f"{spec.id}_gt.png"
            real_name = REAL_UIEB_SAMPLE_MAP.get(spec.id)
            if seed_raw.exists() and seed_gt.exists():
                shutil.copy2(seed_raw, raw_path)
                shutil.copy2(seed_gt, gt_path)
            elif real_name and (uieb_raw_dir / real_name).exists() and (uieb_gt_dir / real_name).exists():
                _copy_resized_sample(uieb_raw_dir / real_name, raw_path)
                _copy_resized_sample(uieb_gt_dir / real_name, gt_path)
            else:
                clean_bgr, depth = _generate_clean_scene(480, 720, seed=spec.seed)
                degraded_bgr = _apply_underwater_degradation(clean_bgr, depth, spec)
                cv2.imwrite(str(gt_path), clean_bgr)
                cv2.imwrite(str(raw_path), degraded_bgr)

    demo_video = settings.samples_dir / "underwater_demo.mp4"
    if not demo_video.exists():
        seed_video = seed_dir / "underwater_demo.mp4"
        if seed_video.exists():
            shutil.copy2(seed_video, demo_video)
        else:
            _generate_sample_video(demo_video)


def _generate_sample_video(output_path: Path) -> None:
    """生成一段 3 秒 15fps 的水下鱼群蓝偏演示短视频（浏览器可直接播放的 H.264）."""
    spec = SAMPLE_SPECS[0]
    w, h, fps, n_frames = 480, 320, 15, 45
    tmp_path = output_path.with_suffix(".raw.mp4")

    writer = cv2.VideoWriter(str(tmp_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    try:
        for i in range(n_frames):
            clean_bgr, depth = _generate_clean_scene(h, w, seed=spec.seed, frame_shift=i * 0.25)
            frame = _apply_underwater_degradation(clean_bgr, depth, spec)
            writer.write(frame)
    finally:
        writer.release()

    if shutil.which("ffmpeg"):
        try:
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(tmp_path),
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(output_path),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            tmp_path.unlink(missing_ok=True)
            return
        except Exception:
            pass
    tmp_path.replace(output_path)


def list_sample_images() -> list[dict]:
    ensure_sample_assets()
    results = []
    for spec in SAMPLE_SPECS:
        raw_path = settings.samples_dir / f"{spec.id}.png"
        gt_path = settings.samples_dir / f"{spec.id}_gt.png"
        img = cv2.imread(str(raw_path))
        h, w = img.shape[:2] if img is not None else (480, 720)
        results.append(
            {
                "id": spec.id,
                "name": spec.name,
                "scene_type": spec.scene_type,
                "description": spec.description,
                "image_url": settings.to_storage_url(raw_path),
                "gt_url": settings.to_storage_url(gt_path) if gt_path.exists() else None,
                "width": w,
                "height": h,
            }
        )
    return results


def get_sample_paths(sample_id: str) -> tuple[Path, Path | None, str]:
    ensure_sample_assets()
    for spec in SAMPLE_SPECS:
        if spec.id == sample_id:
            raw_path = settings.samples_dir / f"{spec.id}.png"
            gt_path = settings.samples_dir / f"{spec.id}_gt.png"
            return raw_path, (gt_path if gt_path.exists() else None), f"{spec.id}.png"
    raise KeyError(f"未找到样例图片: {sample_id}")


def get_sample_video_info() -> dict | None:
    ensure_sample_assets()
    video_path = settings.samples_dir / "underwater_demo.mp4"
    if not video_path.exists():
        return None
    return {
        "id": "underwater_demo",
        "name": "深海珊瑚礁鱼群演示短视频（3秒）",
        "description": "模拟深海蓝偏水下鱼群游动场景，用于快速体验视频逐帧增强与左右分屏对比。",
        "video_url": settings.to_storage_url(video_path),
        "duration_sec": 3.0,
    }
