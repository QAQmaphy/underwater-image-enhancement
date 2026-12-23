"""历史记录检索、详情回看、删除与 CSV 报告导出接口."""

from __future__ import annotations

import csv
import io
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import EnhanceItem, EnhanceTask
from app.db.schemas import HistoryListItem, HistoryListResponse, TaskStatusResponse
from app.services.task_service import task_to_response

router = APIRouter()


@router.get("/history", response_model=HistoryListResponse, summary="分页查询增强历史记录")
def list_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=100),
    task_type: str | None = Query(None),
    algorithm_code: str | None = Query(None),
    keyword: str | None = Query(None),
    db: Session = Depends(get_db),
) -> HistoryListResponse:
    q = db.query(EnhanceTask)
    if task_type:
        q = q.filter(EnhanceTask.task_type == task_type)
    if algorithm_code:
        q = q.filter(EnhanceTask.algorithm_code.contains(algorithm_code))
    if keyword:
        q = q.filter(EnhanceTask.source_name.contains(keyword))

    total = q.count()
    rows = (
        q.order_by(desc(EnhanceTask.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items: list[HistoryListItem] = []
    for task in rows:
        t_items = task.items
        preview_in = settings.to_storage_url(
            t_items[0].input_path if t_items else task.input_media_path
        )
        preview_out = settings.to_storage_url(
            t_items[0].output_path if t_items else task.output_media_path
        )
        if task.task_type == "video" and not t_items:
            preview_in = None
            preview_out = None

        avg_uiqm_b = (
            round(sum(i.uiqm_before for i in t_items) / len(t_items), 4) if t_items else None
        )
        avg_uiqm_a = (
            round(sum(i.uiqm_after for i in t_items) / len(t_items), 4) if t_items else None
        )
        avg_uciqe_b = (
            round(sum(i.uciqe_before for i in t_items) / len(t_items), 4) if t_items else None
        )
        avg_uciqe_a = (
            round(sum(i.uciqe_after for i in t_items) / len(t_items), 4) if t_items else None
        )

        items.append(
            HistoryListItem(
                task_id=task.id,
                task_type=task.task_type,
                algorithm_code=task.algorithm_code,
                algorithm_name=task.algorithm_name,
                status=task.status,
                total_count=task.total_count,
                completed_count=task.completed_count,
                elapsed_ms=round(task.elapsed_ms, 2),
                source_name=task.source_name,
                preview_input_url=preview_in,
                preview_output_url=preview_out,
                avg_uiqm_before=avg_uiqm_b,
                avg_uiqm_after=avg_uiqm_a,
                avg_uciqe_before=avg_uciqe_b,
                avg_uciqe_after=avg_uciqe_a,
                created_at=task.created_at,
            )
        )

    return HistoryListResponse(total=total, page=page, page_size=page_size, items=items)


@router.get("/history/export", summary="导出全部历史评估指标 CSV 报告")
def export_history_csv(db: Session = Depends(get_db)) -> StreamingResponse:
    rows = (
        db.query(EnhanceItem, EnhanceTask)
        .join(EnhanceTask, EnhanceItem.task_id == EnhanceTask.id)
        .order_by(desc(EnhanceItem.created_at))
        .all()
    )

    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM for seamless Excel opening
    writer = csv.writer(buf)
    writer.writerow(
        [
            "任务ID",
            "任务类型",
            "源文件名",
            "算法代号",
            "算法名称",
            "宽",
            "高",
            "推理耗时(ms)",
            "增强前UIQM",
            "增强后UIQM",
            "UIQM提升",
            "增强前UCIQE",
            "增强后UCIQE",
            "UCIQE提升",
            "PSNR(dB)",
            "SSIM",
            "创建时间",
        ]
    )
    for item, task in rows:
        writer.writerow(
            [
                task.id,
                task.task_type,
                item.original_filename,
                item.algorithm_code,
                item.algorithm_name,
                item.width,
                item.height,
                round(item.infer_ms, 2),
                item.uiqm_before,
                item.uiqm_after,
                round(item.uiqm_after - item.uiqm_before, 4),
                item.uciqe_before,
                item.uciqe_after,
                round(item.uciqe_after - item.uciqe_before, 4),
                item.psnr if item.psnr is not None else "",
                item.ssim if item.ssim is not None else "",
                item.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="underwater_metrics_history.csv"'},
    )


@router.get("/history/{task_id}", response_model=TaskStatusResponse, summary="查看单条历史任务详情")
def get_history_detail(task_id: str, db: Session = Depends(get_db)) -> TaskStatusResponse:
    task = db.get(EnhanceTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="历史任务不存在")
    return task_to_response(task, include_items=True)


def _safe_remove_path(path_str: str | None) -> None:
    if not path_str:
        return
    p = Path(path_str).resolve()
    samples_root = settings.samples_dir.resolve()
    storage_root = settings.storage_dir.resolve()
    # Never delete built-in sample assets or anything outside storage_dir
    if samples_root in p.parents or p == samples_root:
        return
    if storage_root not in p.parents:
        return
    if p.is_file():
        p.unlink(missing_ok=True)


@router.delete("/history/{task_id}", summary="删除指定历史任务及关联产物文件")
def delete_history_task(task_id: str, db: Session = Depends(get_db)) -> dict:
    task = db.get(EnhanceTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="历史任务不存在")

    for item in task.items:
        _safe_remove_path(item.input_path)
        _safe_remove_path(item.output_path)
        _safe_remove_path(item.gt_path)

    _safe_remove_path(task.input_media_path)
    _safe_remove_path(task.output_media_path)
    _safe_remove_path(task.archive_path)

    for folder in (settings.uploads_dir / task_id, settings.outputs_dir / task_id):
        if folder.is_dir():
            shutil.rmtree(folder, ignore_errors=True)

    db.delete(task)
    db.commit()
    return {"deleted": True, "task_id": task_id}
