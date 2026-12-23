"""深度学习模型统一预留扩展基类与插槽定义.

后续毕业设计或扩展阶段如需接入 PyTorch (.pth/.pt) 或 ONNX (.onnx) 水下增强模型
（例如 FUnIE-GAN、Water-Net、Ucolor、U-Shape Transformer 等），只需：
1. 安装深度学习可选依赖: `uv sync --extra dl`
2. 将权重文件放入 `backend/weights/`
3. 在 `backend/app/engines/dl_plugins/` 新建插件类继承 `DeepLearningEnhancerBase`
4. 在 `registry.py` 中注册（或启用自动发现）即可全系统（单图/对比/批处理/视频）立即生效。
"""

from __future__ import annotations

from abc import abstractmethod
from pathlib import Path

import cv2
import numpy as np

from app.core.config import settings
from app.engines.base import AlgorithmInfo, BaseEnhancer


class DeepLearningEnhancerBase(BaseEnhancer):
    """面向 PyTorch / ONNX 深度学习模型的标准化推理适配基类."""

    weight_filename: str = ""
    pad_multiple: int = 16
    max_infer_side: int = 1024

    def __init__(self) -> None:
        self._loaded = False

    @property
    def weight_path(self) -> Path:
        return settings.weights_dir / self.weight_filename

    @staticmethod
    def preprocess_bgr_to_nchw(
        image_bgr: np.ndarray, pad_multiple: int = 16
    ) -> tuple[np.ndarray, tuple[int, int]]:
        """BGR uint8 -> RGB float32 [0, 1] NCHW，并自动反射填充到 pad_multiple 倍数."""
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        h, w = rgb.shape[:2]
        pad_h = (pad_multiple - h % pad_multiple) % pad_multiple
        pad_w = (pad_multiple - w % pad_multiple) % pad_multiple
        if pad_h or pad_w:
            rgb = cv2.copyMakeBorder(rgb, 0, pad_h, 0, pad_w, cv2.BORDER_REFLECT_101)
        tensor = np.transpose(rgb, (2, 0, 1))[None, ...]  # (1, 3, H', W')
        return np.ascontiguousarray(tensor, dtype=np.float32), (h, w)

    @staticmethod
    def postprocess_nchw_to_bgr(tensor: np.ndarray, orig_hw: tuple[int, int]) -> np.ndarray:
        """RGB float32 [0, 1] NCHW -> 裁剪还原原始尺寸并转为 BGR uint8."""
        h, w = orig_hw
        arr = np.squeeze(tensor, axis=0)
        rgb = np.transpose(arr, (1, 2, 0))[:h, :w, :]
        rgb_u8 = (np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)
        return cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2BGR)

    def ensure_loaded(self) -> None:
        if not self._loaded:
            if self.weight_filename and not self.weight_path.exists():
                raise FileNotFoundError(
                    f"未找到模型权重文件: {self.weight_path}，请先将权重放入 backend/weights/"
                )
            self.load_model()
            self._loaded = True

    @abstractmethod
    def load_model(self) -> None:
        """延迟加载 PyTorch 模型或 ONNX Runtime Session."""

    @abstractmethod
    def forward_nchw(
        self, input_nchw: np.ndarray, params: dict[str, float | int]
    ) -> np.ndarray:
        """执行前向推理，输入输出均为 float32 [0, 1] NCHW 数组."""

    def _process(self, image_bgr: np.ndarray, params: dict[str, float | int]) -> np.ndarray:
        self.ensure_loaded()
        orig_h, orig_w = image_bgr.shape[:2]
        work = image_bgr
        resized = False
        if max(orig_h, orig_w) > self.max_infer_side:
            scale = self.max_infer_side / float(max(orig_h, orig_w))
            work = cv2.resize(
                image_bgr,
                (int(round(orig_w * scale)), int(round(orig_h * scale))),
                interpolation=cv2.INTER_AREA,
            )
            resized = True

        inp, hw = self.preprocess_bgr_to_nchw(work, pad_multiple=self.pad_multiple)
        out = self.forward_nchw(inp, params)
        bgr = self.postprocess_nchw_to_bgr(out, hw)
        if resized:
            bgr = cv2.resize(bgr, (orig_w, orig_h), interpolation=cv2.INTER_CUBIC)
        return bgr


class ReservedDeepLearningSlot(BaseEnhancer):
    """深度学习模型扩展预留插槽（向前端和文档明确展示系统扩展能力）."""

    info = AlgorithmInfo(
        code="dl_reserved_slot",
        name="深度学习模型接口（预留插槽）",
        english_name="Deep Learning Plugin Slot (PyTorch / ONNX)",
        category="deep_learning",
        subcategory="可扩展神经网络模型接口（FUnIE-GAN / Water-Net / U-Shape）",
        description="系统已基于策略模式预留标准深度学习推理基类 DeepLearningEnhancerBase，统一封装了张量预处理、16 倍数自动对齐填充与 GPU/CPU 设备管理。后续只需放入 .onnx 或 .pth 模型权重并注册插件即可无缝启用。",
        principle="继承 backend/app/engines/dl_plugins/base_dl.py 中的 DeepLearningEnhancerBase，实现 load_model() 与 forward_nchw() 两个方法即可自动接入单图、多算法对比、批量与视频管线。",
        available=False,
        status_note="接口已就绪，待接入模型权重（详见 backend/app/engines/dl_plugins/example_plugin.py）",
        recommended_for_video=False,
        params=[],
    )

    def _process(self, image_bgr: np.ndarray, params: dict[str, float | int]) -> np.ndarray:
        raise RuntimeError(self.info.status_note)
