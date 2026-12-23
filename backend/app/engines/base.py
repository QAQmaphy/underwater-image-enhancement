"""水下图像增强算法策略模式基类与元数据定义."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Literal

import cv2
import numpy as np
from pydantic import BaseModel, Field


class ParamSpec(BaseModel):
    name: str
    label: str
    type: Literal["float", "int"] = "float"
    min: float
    max: float
    step: float
    default: float | int
    description: str = ""


class AlgorithmInfo(BaseModel):
    code: str
    name: str
    english_name: str
    category: Literal["traditional", "deep_learning"]
    subcategory: str
    description: str
    principle: str
    available: bool = True
    status_note: str = "就绪"
    recommended_for_video: bool = False
    params: list[ParamSpec] = Field(default_factory=list)


class BaseEnhancer(ABC):
    """所有传统算法与深度学习模型的统一接口基类."""

    info: AlgorithmInfo

    def default_params(self) -> dict[str, float | int]:
        return {p.name: p.default for p in self.info.params}

    def validate_params(self, raw_params: dict[str, Any] | None) -> dict[str, float | int]:
        merged = self.default_params()
        if not raw_params:
            return merged
        spec_map = {p.name: p for p in self.info.params}
        for key, value in raw_params.items():
            if key not in spec_map or value is None:
                continue
            spec = spec_map[key]
            try:
                num = float(value)
            except (TypeError, ValueError):
                continue
            num = max(spec.min, min(spec.max, num))
            merged[key] = int(round(num)) if spec.type == "int" else round(num, 4)
        return merged

    def enhance(
        self,
        image_bgr: np.ndarray,
        params: dict[str, Any] | None = None,
        alpha: float = 1.0,
    ) -> np.ndarray:
        """执行图像增强并按 alpha 与原图混合."""
        if not self.info.available:
            raise RuntimeError(f"算法 [{self.info.name}] 当前未启用: {self.info.status_note}")

        if image_bgr is None or image_bgr.size == 0:
            raise ValueError("输入图像为空")

        if image_bgr.ndim == 2:
            image_bgr = cv2.cvtColor(image_bgr, cv2.COLOR_GRAY2BGR)
        elif image_bgr.shape[2] == 4:
            image_bgr = cv2.cvtColor(image_bgr, cv2.COLOR_BGRA2BGR)

        validated = self.validate_params(params)
        enhanced = self._process(image_bgr, validated)
        enhanced = np.clip(enhanced, 0, 255).astype(np.uint8)

        alpha_clamped = float(max(0.0, min(1.0, alpha)))
        if alpha_clamped < 0.999:
            enhanced = cv2.addWeighted(
                enhanced, alpha_clamped, image_bgr, 1.0 - alpha_clamped, 0.0
            )
        return enhanced

    @abstractmethod
    def _process(self, image_bgr: np.ndarray, params: dict[str, float | int]) -> np.ndarray:
        """子类实现具体增强逻辑，输入输出均为 uint8 BGR 图像."""
