"""批量图像异步处理 (ZIP + CSV 导出) 与水下视频逐帧增强 (FFmpeg H.264) 管线."""

from __future__ import annotations

import csv
import io
import json
import shutil
import subprocess
import threading
import time
import uuid
import zipfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import EnhanceItem, EnhanceTask
from app.db.schemas import TaskStatusResponse
from app.engines.registry import registry
from app.metrics.quality import evaluate_enhancement
from app.services.image_service import decode_image_bytes, item_to_response, save_image


_cancel_lock = threading.Lock()
_cancelled_tasks: set[str] = set()


def request_cancel(task_id: str) -> None:
    with _cancel_lock:
        _cancelled_tasks.add(task_id)


def is_cancelled(task_id: str) -> bool:
    with _cancel_lock:
        return task_id in _cancelled_tasks


def clear_cancel(task_id: str) -> None:
    with _cancel_lock:
        _cancelled_tasks.discard(task_id)


def task_to_response(task: EnhanceTask, include_items: bool = True) -> TaskStatusResponse:
    download_url = None
    if task.task_type == "batch" and task.archive_path and Path(task.archive_path).exists():
        download_url = f"{settings.api_prefix}/batch/{task.id}/download"
    elif task.task_type == "video" and task.output_media_path:
        download_url = settings.to_storage_url(task.output_media_path)

    return TaskStatusResponse(
        task_id=task.id,
        task_type=task.task_type,
        algorithm_code=task.algorithm_code,
        algorithm_name=task.algorithm_name,
        params=json.loads(task.params_json or "{}"),
        alpha=task.alpha,
        video_mode=task.video_mode,
        status=task.status,
        progress=round(task.progress, 2),
        total_count=task.total_count,
        completed_count=task.completed_count,
        elapsed_ms=round(task.elapsed_ms, 2),
        fps=round(task.fps, 2) if task.fps is not None else None,
        source_name=task.source_name,
        input_media_url=settings.to_storage_url(task.input_media_path),
        output_media_url=settings.to_storage_url(task.output_media_path),
        download_url=download_url,
        error_msg=task.error_msg,
        created_at=task.created_at,
        updated_at=task.updated_at,
        items=[item_to_response(item) for item in task.items] if include_items else [],
    )


def create_batch_task(
    db: Session,
    files: list[tuple[str, bytes]],
    algorithm_code: str,
    params: dict[str, Any] | None = None,
    alpha: float = 1.0,
) -> tuple[EnhanceTask, list[tuple[str, Path]]]:
    if not files:
        raise ValueError("请至少上传一张图片")
    enhancer = registry.get(algorithm_code)
    if not enhancer.info.available:
        raise ValueError(enhancer.info.status_note)
    validated_params = enhancer.validate_params(params)

    task_id = str(uuid.uuid4())
    batch_upload_dir = settings.uploads_dir / task_id
    batch_upload_dir.mkdir(parents=True, exist_ok=True)

    saved_inputs: list[tuple[str, Path]] = []
    for idx, (filename, content) in enumerate(files):
        img_bgr = decode_image_bytes(content)
        safe_stem = f"{idx:03d}_{Path(filename).stem[:40]}"
        in_path = save_image(img_bgr, batch_upload_dir, safe_stem)
        saved_inputs.append((filename, in_path))

    task = EnhanceTask(
        id=task_id,
        task_type="batch",
        algorithm_code=enhancer.info.code,
        algorithm_name=enhancer.info.name,
        params_json=json.dumps(validated_params, ensure_ascii=False),
        alpha=float(alpha),
        status="pending",
        progress=0.0,
        total_count=len(saved_inputs),
        completed_count=0,
        source_name=f"批量任务 ({len(saved_inputs)} 张图片)",
        input_media_path=str(saved_inputs[0][1]),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task, saved_inputs


def process_batch_task(task_id: str, saved_inputs: list[tuple[str, Path]]) -> None:
    db = SessionLocal()
    try:
        task = db.get(EnhanceTask, task_id)
        if task is None:
            return
        enhancer = registry.get(task.algorithm_code)
        params = json.loads(task.params_json or "{}")

        task.status = "running"
        db.commit()

        batch_out_dir = settings.outputs_dir / task_id
        batch_out_dir.mkdir(parents=True, exist_ok=True)

        total_start = time.perf_counter()
        csv_rows: list[dict[str, Any]] = []
        zip_files: list[tuple[str, Path]] = []

        for idx, (orig_name, in_path) in enumerate(saved_inputs):
            if is_cancelled(task_id):
                task.status = "cancelled"
                task.elapsed_ms = (time.perf_counter() - total_start) * 1000.0
                db.commit()
                return

            img_bgr = cv2.imread(str(in_path), cv2.IMREAD_COLOR)
            if img_bgr is None:
                continue

            t0 = time.perf_counter()
            enhanced_bgr = enhancer.enhance(img_bgr, params=params, alpha=task.alpha)
            infer_ms = (time.perf_counter() - t0) * 1000.0

            out_name = f"{idx + 1:03d}_{Path(orig_name).stem}_{task.algorithm_code}.png"
            out_path = batch_out_dir / out_name
            cv2.imwrite(str(out_path), enhanced_bgr)
            metrics = evaluate_enhancement(img_bgr, enhanced_bgr)
            h, w = enhanced_bgr.shape[:2]

            item = EnhanceItem(
                task_id=task_id,
                original_filename=orig_name,
                algorithm_code=enhancer.info.code,
                algorithm_name=enhancer.info.name,
                params_json=task.params_json,
                input_path=str(in_path),
                output_path=str(out_path),
                width=w,
                height=h,
                infer_ms=round(infer_ms, 2),
                uiqm_before=metrics["uiqm_before"],
                uiqm_after=metrics["uiqm_after"],
                uciqe_before=metrics["uciqe_before"],
                uciqe_after=metrics["uciqe_after"],
                metrics_json=json.dumps(metrics, ensure_ascii=False),
            )
            db.add(item)

            zip_files.append((out_name, out_path))
            csv_rows.append(
                {
                    "filename": orig_name,
                    "output_file": out_name,
                    "algorithm": enhancer.info.name,
                    "width": w,
                    "height": h,
                    "infer_ms": round(infer_ms, 2),
                    "uiqm_before": metrics["uiqm_before"],
                    "uiqm_after": metrics["uiqm_after"],
                    "uiqm_delta": metrics["uiqm_delta"],
                    "uciqe_before": metrics["uciqe_before"],
                    "uciqe_after": metrics["uciqe_after"],
                    "uciqe_delta": metrics["uciqe_delta"],
                }
            )

            task.completed_count = idx + 1
            task.progress = round((idx + 1) / max(len(saved_inputs), 1) * 95.0, 2)
            task.elapsed_ms = (time.perf_counter() - total_start) * 1000.0
            if task.output_media_path is None:
                task.output_media_path = str(out_path)
            db.commit()

        # Package ZIP containing all enhanced images + metrics.csv
        zip_path = settings.exports_dir / f"batch_{task_id}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for arcname, file_path in zip_files:
                zf.write(file_path, arcname=f"enhanced/{arcname}")

            csv_buf = io.StringIO()
            if csv_rows:
                writer = csv.DictWriter(csv_buf, fieldnames=list(csv_rows[0].keys()))
                writer.writeheader()
                writer.writerows(csv_rows)
            zf.writestr("metrics_report.csv", "\ufeff" + csv_buf.getvalue())

        task.archive_path = str(zip_path)
        task.progress = 100.0
        task.status = "completed"
        task.elapsed_ms = (time.perf_counter() - total_start) * 1000.0
        db.commit()
    except Exception as exc:
        task = db.get(EnhanceTask, task_id)
        if task is not None:
            task.status = "failed"
            task.error_msg = str(exc)
            db.commit()
    finally:
        clear_cancel(task_id)
        db.close()


def create_video_task(
    db: Session,
    input_video_path: Path,
    source_name: str,
    algorithm_code: str,
    params: dict[str, Any] | None = None,
    alpha: float = 1.0,
    video_mode: str = "split",
) -> EnhanceTask:
    enhancer = registry.get(algorithm_code)
    if not enhancer.info.available:
        raise ValueError(enhancer.info.status_note)
    validated_params = enhancer.validate_params(params)

    cap = cv2.VideoCapture(str(input_video_path))
    if not cap.isOpened():
        raise ValueError("无法打开视频文件，请确认格式为常见 MP4/AVI/MOV")
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()

    task_id = str(uuid.uuid4())
    task = EnhanceTask(
        id=task_id,
        task_type="video",
        algorithm_code=enhancer.info.code,
        algorithm_name=enhancer.info.name,
        params_json=json.dumps(validated_params, ensure_ascii=False),
        alpha=float(alpha),
        video_mode=video_mode if video_mode in ("split", "enhanced") else "split",
        status="pending",
        progress=0.0,
        total_count=min(max(total_frames, 1), settings.max_video_frames),
        completed_count=0,
        source_name=source_name,
        input_media_path=str(input_video_path),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def _compose_split_frame(orig_bgr: np.ndarray, enh_bgr: np.ndarray, algo_label: str) -> np.ndarray:
    """合成左右分屏对比帧（带清晰标签与白色分割线）."""
    h, w = orig_bgr.shape[:2]
    divider = np.full((h, 4, 3), 245, dtype=np.uint8)
    combined = np.hstack([orig_bgr, divider, enh_bgr])

    # Subtle semi-transparent top banners
    overlay = combined.copy()
    cv2.rectangle(overlay, (12, 12), (175, 44), (15, 23, 42), -1)
    cv2.rectangle(overlay, (w + 16, 12), (min(2 * w - 8, w + 250), 44), (14, 116, 144), -1)
    combined = cv2.addWeighted(overlay, 0.72, combined, 0.28, 0.0)

    cv2.putText(
        combined,
        "Original",
        (24, 34),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        combined,
        f"Enhanced ({algo_label})",
        (w + 26, 34),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.60,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    return combined


def _transcode_to_h264(raw_path: Path, final_path: Path) -> None:
    if shutil.which("ffmpeg"):
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_path),
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(final_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        raw_path.unlink(missing_ok=True)
    else:
        raw_path.replace(final_path)


def process_video_task(task_id: str) -> None:
    db = SessionLocal()
    try:
        task = db.get(EnhanceTask, task_id)
        if task is None or not task.input_media_path:
            return

        enhancer = registry.get(task.algorithm_code)
        params = json.loads(task.params_json or "{}")

        cap = cv2.VideoCapture(task.input_media_path)
        if not cap.isOpened():
            task.status = "failed"
            task.error_msg = "无法读取视频流"
            db.commit()
            return

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
        if fps <= 1.0 or fps > 120.0:
            fps = 24.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        max_frames = min(total_frames, settings.max_video_frames) if total_frames > 0 else settings.max_video_frames

        # Cap single-frame width to 720px so CPU real-time enhancement stays crisp & fast
        scale = 1.0
        if width > 720:
            scale = 720.0 / float(width)
            width = 720
            height = int(round(height * scale))
        # Ensure even dimensions for H.264 yuv420p
        width -= width % 2
        height -= height % 2

        out_w = (width * 2 + 4) if task.video_mode == "split" else width
        out_w -= out_w % 2
        raw_out = settings.videos_dir / f"{task_id}_raw.mp4"
        final_out = settings.videos_dir / f"{task_id}_enhanced.mp4"

        writer = cv2.VideoWriter(
            str(raw_out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (out_w, height)
        )
        task.status = "running"
        task.total_count = max(max_frames, 1)
        db.commit()

        start_time = time.perf_counter()
        processed = 0
        keyframe_orig: np.ndarray | None = None
        keyframe_enh: np.ndarray | None = None
        keyframe_infer_ms = 0.0

        try:
            while processed < max_frames:
                if is_cancelled(task_id):
                    task.status = "cancelled"
                    task.elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                    db.commit()
                    raw_out.unlink(missing_ok=True)
                    return

                ok, frame = cap.read()
                if not ok:
                    break
                if scale < 0.999 or frame.shape[1] != width or frame.shape[0] != height:
                    frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)

                t0 = time.perf_counter()
                enhanced = enhancer.enhance(frame, params=params, alpha=task.alpha)
                frame_ms = (time.perf_counter() - t0) * 1000.0

                if processed == 0 or processed == max_frames // 2:
                    keyframe_orig = frame.copy()
                    keyframe_enh = enhanced.copy()
                    keyframe_infer_ms = frame_ms

                if task.video_mode == "split":
                    out_frame = _compose_split_frame(frame, enhanced, enhancer.info.code)
                    if out_frame.shape[1] != out_w:
                        out_frame = cv2.resize(out_frame, (out_w, height))
                else:
                    out_frame = enhanced
                writer.write(out_frame)
                processed += 1

                if processed % 5 == 0 or processed == max_frames:
                    elapsed_s = max(time.perf_counter() - start_time, 1e-4)
                    task.completed_count = processed
                    task.progress = round(min(92.0, processed / max(max_frames, 1) * 92.0), 2)
                    task.elapsed_ms = elapsed_s * 1000.0
                    task.fps = processed / elapsed_s
                    db.commit()
        finally:
            cap.release()
            writer.release()

        if processed == 0:
            task.status = "failed"
            task.error_msg = "视频未解析到有效帧"
            raw_out.unlink(missing_ok=True)
            db.commit()
            return

        _transcode_to_h264(raw_out, final_out)

        # Save representative keyframe evaluation for history & metrics display
        if keyframe_orig is not None and keyframe_enh is not None:
            kf_in = save_image(keyframe_orig, settings.outputs_dir, f"{task_id}_kf_in")
            kf_out = save_image(keyframe_enh, settings.outputs_dir, f"{task_id}_kf_out")
            metrics = evaluate_enhancement(keyframe_orig, keyframe_enh)
            db.add(
                EnhanceItem(
                    task_id=task_id,
                    original_filename=f"{task.source_name} (关键帧评估)",
                    algorithm_code=enhancer.info.code,
                    algorithm_name=enhancer.info.name,
                    params_json=task.params_json,
                    input_path=str(kf_in),
                    output_path=str(kf_out),
                    width=width,
                    height=height,
                    infer_ms=round(keyframe_infer_ms, 2),
                    uiqm_before=metrics["uiqm_before"],
                    uiqm_after=metrics["uiqm_after"],
                    uciqe_before=metrics["uciqe_before"],
                    uciqe_after=metrics["uciqe_after"],
                    metrics_json=json.dumps(metrics, ensure_ascii=False),
                )
            )

        elapsed_s = max(time.perf_counter() - start_time, 1e-4)
        task.total_count = processed
        task.completed_count = processed
        task.output_media_path = str(final_out)
        task.progress = 100.0
        task.status = "completed"
        task.elapsed_ms = elapsed_s * 1000.0
        task.fps = processed / elapsed_s
        db.commit()
    except Exception as exc:
        task = db.get(EnhanceTask, task_id)
        if task is not None:
            task.status = "failed"
            task.error_msg = str(exc)
            db.commit()
    finally:
        clear_cancel(task_id)
        db.close()
