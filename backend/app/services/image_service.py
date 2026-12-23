"""单图增强与多算法横向对比核心业务服务."""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import EnhanceItem, EnhanceTask
from app.db.schemas import (
    CompareEnhanceResponse,
    EnhanceItemResponse,
    HistogramData,
    QualityMetricsResponse,
    SingleEnhanceResponse,
)
from app.engines.registry import registry
from app.metrics.quality import evaluate_enhancement


def decode_image_bytes(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        raise ValueError("无法解析上传的图片，请确认格式为 PNG/JPG/BMP/WEBP")
    h, w = img.shape[:2]
    if h * w > settings.max_image_pixels:
        scale = (settings.max_image_pixels / float(h * w)) ** 0.5
        img = cv2.resize(
            img,
            (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
            interpolation=cv2.INTER_AREA,
        )
    return img


def load_image_file(path: Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"读取图像失败: {path}")
    return img


def save_image(img_bgr: np.ndarray, directory: Path, stem: str, ext: str = ".png") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{stem}{ext}"
    cv2.imwrite(str(path), img_bgr)
    return path


def item_to_response(item: EnhanceItem) -> EnhanceItemResponse:
    metrics_raw = json.loads(item.metrics_json or "{}")
    params_raw = json.loads(item.params_json or "{}")
    return EnhanceItemResponse(
        id=item.id,
        original_filename=item.original_filename,
        algorithm_code=item.algorithm_code,
        algorithm_name=item.algorithm_name,
        params=params_raw,
        input_url=settings.to_storage_url(item.input_path) or "",
        output_url=settings.to_storage_url(item.output_path) or "",
        gt_url=settings.to_storage_url(item.gt_path) if item.gt_path else None,
        width=item.width,
        height=item.height,
        infer_ms=round(item.infer_ms, 2),
        metrics=QualityMetricsResponse(
            uiqm_before=metrics_raw.get("uiqm_before", item.uiqm_before),
            uiqm_after=metrics_raw.get("uiqm_after", item.uiqm_after),
            uiqm_delta=metrics_raw.get("uiqm_delta", round(item.uiqm_after - item.uiqm_before, 4)),
            uiqm_detail_before=metrics_raw.get("uiqm_detail_before", {}),
            uiqm_detail_after=metrics_raw.get("uiqm_detail_after", {}),
            uciqe_before=metrics_raw.get("uciqe_before", item.uciqe_before),
            uciqe_after=metrics_raw.get("uciqe_after", item.uciqe_after),
            uciqe_delta=metrics_raw.get(
                "uciqe_delta", round(item.uciqe_after - item.uciqe_before, 4)
            ),
            psnr=metrics_raw.get("psnr", item.psnr),
            ssim=metrics_raw.get("ssim", item.ssim),
            histogram_before=HistogramData(**metrics_raw["histogram_before"]),
            histogram_after=HistogramData(**metrics_raw["histogram_after"]),
        ),
    )


def run_single_enhancement(
    db: Session,
    image_bgr: np.ndarray,
    filename: str,
    algorithm_code: str,
    params: dict[str, Any] | None = None,
    alpha: float = 1.0,
    gt_bgr: np.ndarray | None = None,
    save_history: bool = True,
) -> SingleEnhanceResponse:
    enhancer = registry.get(algorithm_code)
    validated_params = enhancer.validate_params(params)

    task_id = str(uuid.uuid4())
    # 未保存历史的实时滑块预览写入 temp_preview 临时目录，关闭软件时自动彻底清空
    in_dir = settings.uploads_dir if save_history else settings.temp_preview_dir
    out_dir = settings.outputs_dir if save_history else settings.temp_preview_dir
    input_path = save_image(image_bgr, in_dir, f"{task_id}_in")
    gt_path = save_image(gt_bgr, in_dir, f"{task_id}_gt") if gt_bgr is not None else None

    t0 = time.perf_counter()
    enhanced_bgr = enhancer.enhance(image_bgr, params=validated_params, alpha=alpha)
    infer_ms = (time.perf_counter() - t0) * 1000.0

    output_path = save_image(enhanced_bgr, out_dir, f"{task_id}_{algorithm_code}")
    metrics = evaluate_enhancement(image_bgr, enhanced_bgr, gt_bgr=gt_bgr)
    h, w = enhanced_bgr.shape[:2]

    item_model = EnhanceItem(
        task_id=task_id,
        original_filename=filename,
        algorithm_code=enhancer.info.code,
        algorithm_name=enhancer.info.name,
        params_json=json.dumps(validated_params, ensure_ascii=False),
        input_path=str(input_path),
        output_path=str(output_path),
        gt_path=str(gt_path) if gt_path else None,
        width=w,
        height=h,
        infer_ms=round(infer_ms, 2),
        uiqm_before=metrics["uiqm_before"],
        uiqm_after=metrics["uiqm_after"],
        uciqe_before=metrics["uciqe_before"],
        uciqe_after=metrics["uciqe_after"],
        psnr=metrics["psnr"],
        ssim=metrics["ssim"],
        metrics_json=json.dumps(metrics, ensure_ascii=False),
    )

    if save_history:
        task_model = EnhanceTask(
            id=task_id,
            task_type="single",
            algorithm_code=enhancer.info.code,
            algorithm_name=enhancer.info.name,
            params_json=json.dumps(validated_params, ensure_ascii=False),
            alpha=float(alpha),
            status="completed",
            progress=100.0,
            total_count=1,
            completed_count=1,
            elapsed_ms=round(infer_ms, 2),
            source_name=filename,
            input_media_path=str(input_path),
            output_media_path=str(output_path),
        )
        task_model.items.append(item_model)
        db.add(task_model)
        db.commit()
        db.refresh(item_model)
    else:
        item_model.id = 0

    return SingleEnhanceResponse(task_id=task_id, item=item_to_response(item_model))


def run_compare_enhancement(
    db: Session,
    image_bgr: np.ndarray,
    filename: str,
    algorithm_codes: list[str],
    alpha: float = 1.0,
    gt_bgr: np.ndarray | None = None,
) -> CompareEnhanceResponse:
    valid_codes = [c for c in algorithm_codes if registry.has(c) and registry.get(c).info.available]
    if not valid_codes:
        raise ValueError("请至少选择一个可用的水下增强算法")

    task_id = str(uuid.uuid4())
    input_path = save_image(image_bgr, settings.uploads_dir, f"{task_id}_in")
    gt_path = save_image(gt_bgr, settings.uploads_dir, f"{task_id}_gt") if gt_bgr is not None else None

    total_start = time.perf_counter()
    item_models: list[EnhanceItem] = []

    for code in valid_codes:
        enhancer = registry.get(code)
        params = enhancer.default_params()

        t0 = time.perf_counter()
        enhanced_bgr = enhancer.enhance(image_bgr, params=params, alpha=alpha)
        infer_ms = (time.perf_counter() - t0) * 1000.0

        output_path = save_image(enhanced_bgr, settings.outputs_dir, f"{task_id}_{code}")
        metrics = evaluate_enhancement(image_bgr, enhanced_bgr, gt_bgr=gt_bgr)
        h, w = enhanced_bgr.shape[:2]

        item_models.append(
            EnhanceItem(
                task_id=task_id,
                original_filename=filename,
                algorithm_code=enhancer.info.code,
                algorithm_name=enhancer.info.name,
                params_json=json.dumps(params, ensure_ascii=False),
                input_path=str(input_path),
                output_path=str(output_path),
                gt_path=str(gt_path) if gt_path else None,
                width=w,
                height=h,
                infer_ms=round(infer_ms, 2),
                uiqm_before=metrics["uiqm_before"],
                uiqm_after=metrics["uiqm_after"],
                uciqe_before=metrics["uciqe_before"],
                uciqe_after=metrics["uciqe_after"],
                psnr=metrics["psnr"],
                ssim=metrics["ssim"],
                metrics_json=json.dumps(metrics, ensure_ascii=False),
            )
        )

    total_ms = (time.perf_counter() - total_start) * 1000.0
    task_model = EnhanceTask(
        id=task_id,
        task_type="compare",
        algorithm_code=",".join(valid_codes),
        algorithm_name=f"多算法对比 ({len(valid_codes)}种)",
        params_json=json.dumps({"algorithms": valid_codes}, ensure_ascii=False),
        alpha=float(alpha),
        status="completed",
        progress=100.0,
        total_count=len(valid_codes),
        completed_count=len(valid_codes),
        elapsed_ms=round(total_ms, 2),
        source_name=filename,
        input_media_path=str(input_path),
        output_media_path=str(item_models[0].output_path),
    )
    task_model.items.extend(item_models)
    db.add(task_model)
    db.commit()
    db.refresh(task_model)

    return CompareEnhanceResponse(
        task_id=task_id,
        source_name=filename,
        input_url=settings.to_storage_url(input_path) or "",
        gt_url=settings.to_storage_url(gt_path) if gt_path else None,
        elapsed_ms=round(total_ms, 2),
        items=[item_to_response(item) for item in task_model.items],
    )
