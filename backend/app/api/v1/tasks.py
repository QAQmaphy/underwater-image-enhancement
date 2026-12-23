"""批量图像处理、水下视频增强与任务状态查询接口."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import EnhanceTask
from app.db.schemas import TaskStatusResponse
from app.services.dataset_library import resolve_dataset_image
from app.services.samples import ensure_sample_assets
from app.services.task_service import (
    create_batch_task,
    create_video_task,
    process_batch_task,
    process_video_task,
    request_cancel,
    task_to_response,
)

router = APIRouter()


def _parse_params(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"params 格式错误: {exc}") from exc


@router.post("/batch/create", response_model=TaskStatusResponse, summary="创建批量图像增强任务")
async def create_batch(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] | None = File(None),
    dataset_items: str | None = Form(None),
    algorithm_code: str = Form("ancuti_fusion"),
    params: str = Form("{}"),
    alpha: float = Form(1.0),
    db: Session = Depends(get_db),
) -> TaskStatusResponse:
    parsed_params = _parse_params(params)
    payloads: list[tuple[str, bytes]] = []

    if files:
        for f in files:
            content = await f.read()
            if content:
                payloads.append((f.filename or "image.png", content))

    if dataset_items:
        try:
            picked = json.loads(dataset_items)
            if not isinstance(picked, list):
                raise ValueError("dataset_items 必须是数组")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"dataset_items 格式错误: {exc}") from exc

        for entry in picked:
            ds_id = str(entry.get("dataset_id", ""))
            fname = str(entry.get("filename", ""))
            if not ds_id or not fname:
                continue
            try:
                raw_path, _, safe_name = resolve_dataset_image(ds_id, fname)
            except (KeyError, FileNotFoundError, ValueError) as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            payloads.append((f"{ds_id}_{safe_name}", raw_path.read_bytes()))

    try:
        task, saved_inputs = create_batch_task(
            db=db,
            files=payloads,
            algorithm_code=algorithm_code,
            params=parsed_params,
            alpha=alpha,
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    background_tasks.add_task(process_batch_task, task.id, saved_inputs)
    return task_to_response(task, include_items=False)


@router.get("/batch/{task_id}/download", summary="下载批量增强结果 ZIP 包（含指标 CSV）")
def download_batch_zip(task_id: str, db: Session = Depends(get_db)) -> FileResponse:
    task = db.get(EnhanceTask, task_id)
    if task is None or task.task_type != "batch":
        raise HTTPException(status_code=404, detail="批量任务不存在")
    if not task.archive_path or not Path(task.archive_path).exists():
        raise HTTPException(status_code=400, detail="结果压缩包尚未生成")
    return FileResponse(
        path=task.archive_path,
        media_type="application/zip",
        filename=f"underwater_batch_{task_id[:8]}.zip",
    )


@router.post("/video/create", response_model=TaskStatusResponse, summary="创建水下视频逐帧增强任务")
async def create_video(
    background_tasks: BackgroundTasks,
    algorithm_code: str = Form("clahe_wb"),
    params: str = Form("{}"),
    alpha: float = Form(1.0),
    video_mode: str = Form("split"),
    use_sample_video: bool = Form(False),
    file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
) -> TaskStatusResponse:
    parsed_params = _parse_params(params)

    if file is not None and file.filename:
        ext = Path(file.filename).suffix.lower() or ".mp4"
        if ext not in (".mp4", ".avi", ".mov", ".mkv", ".webm"):
            raise HTTPException(status_code=400, detail="不支持的视频格式，请上传 MP4/AVI/MOV/MKV")
        in_path = settings.videos_dir / f"{uuid.uuid4()}_in{ext}"
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="上传的视频文件为空")
        in_path.write_bytes(content)
        source_name = file.filename
    elif use_sample_video:
        ensure_sample_assets()
        sample_video = settings.samples_dir / "underwater_demo.mp4"
        if not sample_video.exists():
            raise HTTPException(status_code=404, detail="内置演示视频不存在")
        in_path = sample_video
        source_name = "underwater_demo.mp4（内置样例）"
    else:
        raise HTTPException(status_code=400, detail="请上传水下视频或勾选使用内置演示视频")

    try:
        task = create_video_task(
            db=db,
            input_video_path=in_path,
            source_name=source_name,
            algorithm_code=algorithm_code,
            params=parsed_params,
            alpha=alpha,
            video_mode=video_mode,
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    background_tasks.add_task(process_video_task, task.id)
    return task_to_response(task, include_items=False)


@router.get("/tasks/{task_id}", response_model=TaskStatusResponse, summary="查询异步任务状态与结果")
def get_task_status(task_id: str, db: Session = Depends(get_db)) -> TaskStatusResponse:
    task = db.get(EnhanceTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task_to_response(task, include_items=True)


@router.post("/tasks/{task_id}/cancel", summary="取消正在执行的批量或视频任务")
def cancel_task(task_id: str, db: Session = Depends(get_db)) -> dict:
    task = db.get(EnhanceTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status in ("completed", "failed", "cancelled"):
        return {"task_id": task_id, "status": task.status, "message": "任务已结束"}
    request_cancel(task_id)
    return {"task_id": task_id, "status": "cancelling", "message": "已发送取消信号"}
