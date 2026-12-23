"""深度学习模型接入示例模板（ONNX Runtime / PyTorch）.

使用步骤:
1. 运行 `uv sync --extra dl` 安装 onnxruntime / torch
2. 将训练好的水下增强模型（如 funie_gan.onnx）放到 `backend/weights/funie_gan.onnx`
3. 取消本文件在 `registry.py` 中的注册注释，重启后端即可在前端工作台直接选择运行。
"""

from __future__ import annotations

import numpy as np

from app.engines.base import AlgorithmInfo
from app.engines.dl_plugins.base_dl import DeepLearningEnhancerBase


class OnnxUnderwaterEnhancerTemplate(DeepLearningEnhancerBase):
    """通用 ONNX 水下增强模型接入模板（仅需约 25 行代码）."""

    weight_filename = "funie_gan.onnx"
    pad_multiple = 32

    info = AlgorithmInfo(
        code="dl_onnx_funie",
        name="FUnIE-GAN (ONNX 深度学习模型)",
        english_name="FUnIE-GAN (ONNX Runtime)",
        category="deep_learning",
        subcategory="生成对抗网络 / 轻量化实时增强",
        description="通过 ONNX Runtime 推理的轻量化水下图像增强神经网络示例模板。",
        principle="输入 RGB 归一化张量 (1, 3, H, W)，经 U-Net 编码器-解码器网络直接预测增强后的水下图像。",
        available=False,
        status_note="示例模板：放入 backend/weights/funie_gan.onnx 后启用",
        recommended_for_video=True,
        params=[],
    )

    def __init__(self) -> None:
        super().__init__()
        self._session = None
        self._input_name = ""

    def load_model(self) -> None:
        import onnxruntime as ort  # 延迟导入，保证传统模式零重型依赖

        providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        self._session = ort.InferenceSession(str(self.weight_path), providers=providers)
        self._input_name = self._session.get_inputs()[0].name

    def forward_nchw(
        self, input_nchw: np.ndarray, params: dict[str, float | int]
    ) -> np.ndarray:
        assert self._session is not None
        # 若模型输入范围为 [-1, 1]，可在此转换为 input_nchw * 2.0 - 1.0 并在输出做 (out + 1.0) / 2.0
        outputs = self._session.run(None, {self._input_name: input_nchw})
        return np.asarray(outputs[0], dtype=np.float32)
