#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "[1/3] 构建 Vue 3 前端产物..."
(cd frontend && pnpm build)

echo "[2/3] 同步 PyInstaller 打包依赖..."
UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple uv sync --python 3.11 --extra desktop

echo "[3/3] 执行 PyInstaller 打包 Linux 可执行应用..."
uv run pyinstaller --clean --noconfirm packaging/AquaVision.spec

mkdir -p dist/AquaVision/datasets/custom
if [ -d "datasets/U45" ]; then
  cp -r datasets/U45 dist/AquaVision/datasets/
fi
if [ -d "backend/storage/samples" ]; then
  mkdir -p dist/AquaVision/storage
  cp -r backend/storage/samples dist/AquaVision/storage/
fi
cp packaging/使用说明.txt dist/AquaVision/

echo "✅ Linux 独立应用打包完成: dist/AquaVision/AquaVision"
