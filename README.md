# 水下图像增强系统设计与实现（AquaVision Studio）

一套面向软件综合设计的前后端分离水下图像增强系统，内置 **4 种原理互补的经典传统水下增强算法**（零训练、纯 CPU 毫秒级运行、支持前端实时滑块调参），同时基于策略模式**完整预留 PyTorch / ONNX 深度学习模型插件接口**，便于后续毕业设计无缝扩展。

---

## 核心功能一览

1. **单图增强工作台（免登录直达）**
   - 支持拖拽上传图片或一键载入 4 种内置物理退化水下样例（深海蓝偏、近岸绿偏、重度散射雾化、深水低照度，均附带参考真值 GT）。
   - 支持拖动滑块**实时调节算法参数与增强融合强度 $\alpha$**，即时预览效果。
   - 提供 **左右拖动分屏对比**、**并排 + 2.5× 同步局部放大镜**、**仅看结果** 三种检视模式。
   - 自动计算水下无参考指标 **UIQM（含 UICM/UISM/UIConM）**、**UCIQE**、有参考指标 **PSNR / SSIM**，并用 ECharts 绘制增强前后 **RGB 三通道直方图**。
2. **多算法横向对比实验室**
   - 一键对同一张水下图像并行对比 4 种传统算法，输出视觉矩阵、指标最优高亮对比表、UIQM/UCIQE 柱折图、多维雷达图及各算法 RGB 直方图对比。
3. **批量图像处理与水下视频增强**
   - **批量图像**：多图异步处理、实时进度反馈，一键下载包含全部增强图与 `metrics_report.csv` 的 ZIP 压缩包。
   - **视频增强**：上传水下视频或一键使用内置 3 秒鱼群演示视频，支持“**左右分屏对比视频**”与“**纯增强视频**”两种输出模式，经 FFmpeg 转封装为浏览器原生可播放的 H.264 MP4，支持实时进度、FPS 显示与随时取消。
4. **历史记录与评估报表导出**
   - SQLite 自动持久化所有单图、对比、批处理与视频任务，支持筛选检索、弹窗回看、清理文件与一键导出全部实验指标 CSV。
5. **算法原理与深度学习模型扩展中心**
   - 展示系统运行环境（Python / OpenCV / FFmpeg / GPU）、4 种传统算法核心原理，以及预留的 `DeepLearningEnhancerBase` 插件规范。

---

## 快速启动

### 1. 环境准备（首次运行）

```bash
# 后端 Python 3.11 依赖（使用 uv 自动管理隔离虚拟环境）
UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple uv sync --python 3.11 --extra dev

# 前端 Vue 3 依赖
cd frontend && pnpm install --registry=https://registry.npmmirror.com
```

### 2. 一键启动前后端开发服务

```bash
chmod +x scripts/start_dev.sh
./scripts/start_dev.sh
```

启动后访问：
- 前端界面：http://127.0.0.1:5173
- 后端 Swagger API 文档：http://127.0.0.1:8000/docs

### 3. 运行后端自动化测试

```bash
uv run pytest -v
```

---

## 预留深度学习模型接入指南

项目后端在 `backend/app/engines/dl_plugins/` 下预留了标准化深度学习适配基类 `DeepLearningEnhancerBase`（已内置 RGB 归一化、16/32 倍数自动反射填充与裁剪、大图保护缩放与延迟加载机制）。

后续接入 PyTorch 或 ONNX 模型（如 FUnIE-GAN、Water-Net、U-Shape Transformer）仅需 3 步：

1. 安装深度学习依赖：`uv sync --extra dl`
2. 将导出的 `.onnx` 或 `.pth` 权重文件放入 `backend/weights/`
3. 参考 `backend/app/engines/dl_plugins/example_plugin.py` 继承 `DeepLearningEnhancerBase` 实现 `load_model()` 与 `forward_nchw()`，并在 `backend/app/engines/registry.py` 中注册，无需修改任何后端路由或前端页面即可全系统生效。
