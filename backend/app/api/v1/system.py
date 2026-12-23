"""算法注册表、样例库与系统状态接口."""

from __future__ import annotations

import platform
import shutil
import socket
import subprocess

import cv2
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import EnhanceItem, EnhanceTask
from app.db.schemas import SampleImageInfo, SampleVideoInfo, SystemStatusResponse
from app.engines.base import AlgorithmInfo
from app.engines.registry import registry
from app.services.samples import get_sample_video_info, list_sample_images

router = APIRouter()


def _detect_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def _detect_gpu() -> tuple[bool, str | None]:
    if not shutil.which("nvidia-smi"):
        return False, None
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            text=True,
            timeout=3,
        ).strip()
        if out:
            return True, out.splitlines()[0]
    except Exception:
        pass
    return False, None


@router.get("/algorithms", response_model=list[AlgorithmInfo], summary="获取已注册算法及参数定义")
def get_algorithms(only_available: bool = False) -> list[AlgorithmInfo]:
    return registry.list_infos(only_available=only_available)


@router.get("/samples", summary="获取内置水下测试样例图与演示短视频")
def get_samples() -> dict:
    images = [SampleImageInfo(**item) for item in list_sample_images()]
    video_raw = get_sample_video_info()
    video = SampleVideoInfo(**video_raw) if video_raw else None
    return {"images": images, "video": video}


@router.get("/system/status", response_model=SystemStatusResponse, summary="获取系统运行状态与统计")
def get_system_status(db: Session = Depends(get_db)) -> SystemStatusResponse:
    gpu_ok, gpu_name = _detect_gpu()
    infos = registry.list_infos(only_available=False)
    trad_count = sum(1 for a in infos if a.category == "traditional" and a.available)
    dl_count = sum(1 for a in infos if a.category == "deep_learning" and a.available)

    total_tasks = int(db.query(func.count(EnhanceTask.id)).scalar() or 0)
    total_images = int(db.query(func.count(EnhanceItem.id)).scalar() or 0)

    usage_rows = (
        db.query(
            EnhanceItem.algorithm_code,
            EnhanceItem.algorithm_name,
            func.count(EnhanceItem.id).label("count"),
            func.avg(EnhanceItem.infer_ms).label("avg_ms"),
            func.avg(EnhanceItem.uiqm_after - EnhanceItem.uiqm_before).label("avg_uiqm_gain"),
            func.avg(EnhanceItem.uciqe_after - EnhanceItem.uciqe_before).label("avg_uciqe_gain"),
        )
        .group_by(EnhanceItem.algorithm_code, EnhanceItem.algorithm_name)
        .all()
    )
    usage = [
        {
            "algorithm_code": row.algorithm_code,
            "algorithm_name": row.algorithm_name,
            "count": int(row.count),
            "avg_ms": round(float(row.avg_ms or 0.0), 2),
            "avg_uiqm_gain": round(float(row.avg_uiqm_gain or 0.0), 4),
            "avg_uciqe_gain": round(float(row.avg_uciqe_gain or 0.0), 4),
        }
        for row in usage_rows
    ]

    return SystemStatusResponse(
        app_name=settings.app_name,
        app_version=settings.app_version,
        python_version=platform.python_version(),
        opencv_version=cv2.__version__,
        ffmpeg_available=shutil.which("ffmpeg") is not None,
        gpu_available=gpu_ok,
        gpu_name=gpu_name,
        lan_ip=_detect_lan_ip(),
        traditional_algorithm_count=trad_count,
        dl_plugin_count=dl_count,
        total_tasks=total_tasks,
        total_enhanced_images=total_images,
        algorithm_usage=usage,
    )
