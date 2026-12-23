#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -f "frontend/dist/index.html" ]; then
  echo "📦 正在构建前端静态产物..."
  (cd frontend && pnpm build)
fi

echo "🚀 正在启动单端口桌面版 AquaVision（无需单独启动 Vite）..."
exec "$ROOT_DIR/.venv/bin/python" "$ROOT_DIR/backend/desktop_app.py" "$@"
