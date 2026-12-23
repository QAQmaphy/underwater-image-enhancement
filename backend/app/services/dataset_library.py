"""本地测试数据集快捷库管理（UIEB-T90 / U45 蓝偏·绿偏·雾化 / UIEB-C60）."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2

from app.core.config import PROJECT_ROOT, settings


@dataclass(frozen=True)
class DatasetCollectionSpec:
    id: str
    name: str
    tag: str
    description: str
    raw_rel: str
    gt_rel: str | None = None


DATASET_SPECS: list[DatasetCollectionSpec] = [
    DatasetCollectionSpec(
        id="uieb_t90",
        name="UIEB-T90（含真值 GT）",
        tag="有参考配对",
        description="90 对真实水下退化图与专家参考真值图，选中后可自动计算 PSNR 与 SSIM。",
        raw_rel="datasets/UIEB_T90/raw",
        gt_rel="datasets/UIEB_T90/gt",
    ),
    DatasetCollectionSpec(
        id="u45_blue",
        name="U45 · 蓝偏场景",
        tag="蓝偏退化",
        description="15 张典型蓝偏真实水下测试图像。",
        raw_rel="datasets/U45/blue",
    ),
    DatasetCollectionSpec(
        id="u45_green",
        name="U45 · 绿偏场景",
        tag="绿偏退化",
        description="15 张典型绿偏真实水下测试图像。",
        raw_rel="datasets/U45/green",
    ),
    DatasetCollectionSpec(
        id="u45_haze",
        name="U45 · 雾化散射",
        tag="高散射雾化",
        description="15 张典型高浑浊雾化真实水下测试图像。",
        raw_rel="datasets/U45/haze",
    ),
    DatasetCollectionSpec(
        id="uieb_c60",
        name="UIEB-C60 挑战集",
        tag="高难度无参考",
        description="60 张复杂低质水下挑战图像，适合检验极端场景泛化能力。",
        raw_rel="datasets/UIEB_C60",
    ),
    DatasetCollectionSpec(
        id="custom",
        name="自定义测试图库",
        tag="随时拖入",
        description="直接把自己的水下图片放进 datasets/custom/ 目录，打开弹窗即可自动识别显示。",
        raw_rel="datasets/custom",
    ),
]

_SPEC_MAP: dict[str, DatasetCollectionSpec] = {s.id: s for s in DATASET_SPECS}
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def _natural_sort_key(path: Path) -> tuple[int, str]:
    stem = path.stem
    digits = "".join(ch for ch in stem if ch.isdigit())
    return (int(digits) if digits else 0, path.name.lower())


def _list_valid_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    files = [p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in _IMAGE_EXTS]
    files.sort(key=_natural_sort_key)
    return files


def list_dataset_collections() -> list[dict]:
    results = []
    for spec in DATASET_SPECS:
        raw_dir = PROJECT_ROOT / spec.raw_rel
        files = _list_valid_files(raw_dir)
        gt_dir = (PROJECT_ROOT / spec.gt_rel) if spec.gt_rel else None
        has_gt = bool(gt_dir and gt_dir.is_dir())
        results.append(
            {
                "id": spec.id,
                "name": spec.name,
                "tag": spec.tag,
                "description": spec.description,
                "count": len(files),
                "has_gt": has_gt,
            }
        )
    return results


def resolve_dataset_image(dataset_id: str, filename: str) -> tuple[Path, Path | None, str]:
    """安全解析测试库中的单张图片及其可选 GT 路径，防止路径穿越."""
    if dataset_id not in _SPEC_MAP:
        raise KeyError(f"未知的测试数据集: {dataset_id}")
    spec = _SPEC_MAP[dataset_id]
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name:
        raise ValueError("非法文件名")

    raw_dir = (PROJECT_ROOT / spec.raw_rel).resolve()
    raw_path = (raw_dir / safe_name).resolve()
    if raw_dir not in raw_path.parents or not raw_path.is_file():
        raise FileNotFoundError(f"测试库中未找到图片: {dataset_id}/{safe_name}")

    gt_path = None
    if spec.gt_rel:
        gt_dir = (PROJECT_ROOT / spec.gt_rel).resolve()
        cand = (gt_dir / safe_name).resolve()
        if gt_dir in cand.parents and cand.is_file():
            gt_path = cand

    return raw_path, gt_path, safe_name


def list_dataset_images(
    dataset_id: str,
    page: int = 1,
    page_size: int = 24,
    keyword: str | None = None,
) -> dict:
    if dataset_id not in _SPEC_MAP:
        raise KeyError(f"未知的测试数据集: {dataset_id}")
    spec = _SPEC_MAP[dataset_id]
    raw_dir = PROJECT_ROOT / spec.raw_rel
    gt_dir = (PROJECT_ROOT / spec.gt_rel) if spec.gt_rel else None

    files = _list_valid_files(raw_dir)
    if keyword:
        kw = keyword.strip().lower()
        files = [f for f in files if kw in f.name.lower()]

    total = len(files)
    start = (page - 1) * page_size
    sliced = files[start : start + page_size]

    items = []
    for f in sliced:
        has_gt = bool(gt_dir and (gt_dir / f.name).is_file())
        items.append(
            {
                "dataset_id": spec.id,
                "dataset_name": spec.name,
                "filename": f.name,
                "has_gt": has_gt,
                "thumb_url": f"{settings.api_prefix}/datasets/{spec.id}/thumb/{f.name}",
                "image_url": f"/datasets/{Path(spec.raw_rel).relative_to('datasets').as_posix()}/{f.name}",
                "gt_url": (
                    f"/datasets/{Path(spec.gt_rel).relative_to('datasets').as_posix()}/{f.name}"
                    if has_gt and spec.gt_rel
                    else None
                ),
            }
        )

    return {
        "dataset_id": spec.id,
        "dataset_name": spec.name,
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items,
    }


def get_or_create_thumbnail(dataset_id: str, filename: str, max_width: int = 260) -> Path:
    """生成并磁盘缓存 260px JPEG 缩略图，源文件更新时自动重新生成."""
    raw_path, _, safe_name = resolve_dataset_image(dataset_id, filename)
    thumb_dir = settings.storage_dir / "thumbs" / dataset_id
    thumb_dir.mkdir(parents=True, exist_ok=True)
    thumb_path = thumb_dir / f"{Path(safe_name).stem}.jpg"

    if (
        thumb_path.is_file()
        and thumb_path.stat().st_size > 0
        and thumb_path.stat().st_mtime >= raw_path.stat().st_mtime
    ):
        return thumb_path

    img = cv2.imread(str(raw_path), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"无法读取测试图像: {raw_path}")
    h, w = img.shape[:2]
    if w > max_width:
        scale = max_width / float(w)
        img = cv2.resize(img, (max_width, max(1, int(round(h * scale)))), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(thumb_path), img, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
    return thumb_path
