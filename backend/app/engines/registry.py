"""水下图像增强算法注册中心（策略模式统一管理传统算法与深度学习插件）."""

from __future__ import annotations

from app.engines.base import AlgorithmInfo, BaseEnhancer
from app.engines.dl_plugins.base_dl import ReservedDeepLearningSlot
from app.engines.traditional import (
    AncutiFusionEnhancer,
    ClaheWhiteBalanceEnhancer,
    MsrcrEnhancer,
    UdcpEnhancer,
)


class EnhancerRegistry:
    def __init__(self) -> None:
        self._enhancers: dict[str, BaseEnhancer] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        # 四种传统水下图像增强核心算法
        self.register(AncutiFusionEnhancer())
        self.register(ClaheWhiteBalanceEnhancer())
        self.register(MsrcrEnhancer())
        self.register(UdcpEnhancer())
        # 预留深度学习模型插件槽位（后续接入 PyTorch/ONNX 模型时可在此动态注册）
        self.register(ReservedDeepLearningSlot())

    def register(self, enhancer: BaseEnhancer) -> None:
        self._enhancers[enhancer.info.code] = enhancer

    def list_infos(self, only_available: bool = False) -> list[AlgorithmInfo]:
        infos = [e.info for e in self._enhancers.values()]
        if only_available:
            return [info for info in infos if info.available]
        return infos

    def get(self, code: str) -> BaseEnhancer:
        if code not in self._enhancers:
            raise KeyError(f"未知的增强算法代号: {code}")
        return self._enhancers[code]

    def has(self, code: str) -> bool:
        return code in self._enhancers


registry = EnhancerRegistry()
