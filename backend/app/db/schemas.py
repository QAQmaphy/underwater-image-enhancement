from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class HistogramData(BaseModel):
    bins: list[int]
    r: list[float]
    g: list[float]
    b: list[float]
    mean_r: float
    mean_g: float
    mean_b: float


class QualityMetricsResponse(BaseModel):
    uiqm_before: float
    uiqm_after: float
    uiqm_delta: float
    uiqm_detail_before: dict[str, float] = Field(default_factory=dict)
    uiqm_detail_after: dict[str, float] = Field(default_factory=dict)
    uciqe_before: float
    uciqe_after: float
    uciqe_delta: float
    psnr: float | None = None
    ssim: float | None = None
    histogram_before: HistogramData
    histogram_after: HistogramData


class EnhanceItemResponse(BaseModel):
    id: int
    original_filename: str
    algorithm_code: str
    algorithm_name: str
    params: dict[str, Any] = Field(default_factory=dict)
    input_url: str
    output_url: str
    gt_url: str | None = None
    width: int
    height: int
    infer_ms: float
    metrics: QualityMetricsResponse


class SingleEnhanceResponse(BaseModel):
    task_id: str
    item: EnhanceItemResponse


class CompareEnhanceResponse(BaseModel):
    task_id: str
    source_name: str
    input_url: str
    gt_url: str | None = None
    elapsed_ms: float
    items: list[EnhanceItemResponse]


class TaskStatusResponse(BaseModel):
    task_id: str
    task_type: str
    algorithm_code: str
    algorithm_name: str
    params: dict[str, Any] = Field(default_factory=dict)
    alpha: float
    video_mode: str | None = None
    status: str
    progress: float
    total_count: int
    completed_count: int
    elapsed_ms: float
    fps: float | None = None
    source_name: str
    input_media_url: str | None = None
    output_media_url: str | None = None
    download_url: str | None = None
    error_msg: str | None = None
    created_at: datetime
    updated_at: datetime
    items: list[EnhanceItemResponse] = Field(default_factory=list)


class HistoryListItem(BaseModel):
    task_id: str
    task_type: str
    algorithm_code: str
    algorithm_name: str
    status: str
    total_count: int
    completed_count: int
    elapsed_ms: float
    source_name: str
    preview_input_url: str | None = None
    preview_output_url: str | None = None
    avg_uiqm_before: float | None = None
    avg_uiqm_after: float | None = None
    avg_uciqe_before: float | None = None
    avg_uciqe_after: float | None = None
    created_at: datetime


class HistoryListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[HistoryListItem]


class SampleImageInfo(BaseModel):
    id: str
    name: str
    scene_type: str
    description: str
    image_url: str
    gt_url: str | None = None
    width: int
    height: int


class SampleVideoInfo(BaseModel):
    id: str
    name: str
    description: str
    video_url: str
    duration_sec: float


class SystemStatusResponse(BaseModel):
    app_name: str
    app_version: str
    python_version: str
    opencv_version: str
    ffmpeg_available: bool
    gpu_available: bool
    gpu_name: str | None = None
    lan_ip: str = "127.0.0.1"
    traditional_algorithm_count: int
    dl_plugin_count: int
    total_tasks: int
    total_enhanced_images: int
    algorithm_usage: list[dict[str, Any]]
