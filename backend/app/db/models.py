from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EnhanceTask(Base):
    __tablename__ = "enhance_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_type: Mapped[str] = mapped_column(String(20), index=True)  # single|compare|batch|video
    algorithm_code: Mapped[str] = mapped_column(String(64), index=True)
    algorithm_name: Mapped[str] = mapped_column(String(128))
    params_json: Mapped[str] = mapped_column(Text, default="{}")
    alpha: Mapped[float] = mapped_column(Float, default=1.0)
    video_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)  # enhanced|split

    status: Mapped[str] = mapped_column(
        String(20), default="pending", index=True
    )  # pending|running|completed|failed|cancelled
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    total_count: Mapped[int] = mapped_column(Integer, default=1)
    completed_count: Mapped[int] = mapped_column(Integer, default=0)
    elapsed_ms: Mapped[float] = mapped_column(Float, default=0.0)
    fps: Mapped[float | None] = mapped_column(Float, nullable=True)

    source_name: Mapped[str] = mapped_column(String(255), default="")
    input_media_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    output_media_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    archive_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    error_msg: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    items: Mapped[list[EnhanceItem]] = relationship(
        "EnhanceItem",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="EnhanceItem.id",
    )


class EnhanceItem(Base):
    __tablename__ = "enhance_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("enhance_tasks.id", ondelete="CASCADE"), index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    algorithm_code: Mapped[str] = mapped_column(String(64))
    algorithm_name: Mapped[str] = mapped_column(String(128))
    params_json: Mapped[str] = mapped_column(Text, default="{}")

    input_path: Mapped[str] = mapped_column(String(512))
    output_path: Mapped[str] = mapped_column(String(512))
    gt_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    infer_ms: Mapped[float] = mapped_column(Float, default=0.0)

    uiqm_before: Mapped[float] = mapped_column(Float, default=0.0)
    uiqm_after: Mapped[float] = mapped_column(Float, default=0.0)
    uciqe_before: Mapped[float] = mapped_column(Float, default=0.0)
    uciqe_after: Mapped[float] = mapped_column(Float, default=0.0)
    psnr: Mapped[float | None] = mapped_column(Float, nullable=True)
    ssim: Mapped[float | None] = mapped_column(Float, nullable=True)

    metrics_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    task: Mapped[EnhanceTask] = relationship("EnhanceTask", back_populates="items")
