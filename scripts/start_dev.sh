#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "🌊 启动水下图像增强系统 (AquaVision Studio)..."
echo "  - 后端 API: http://127.0.0.1:8000 (Swagger 文档: http://127.0.0.1:8000/docs)"
echo "  - 前端界面: http://127.0.0.1:5173"
echo "  按 Ctrl+C 同时停止前后端服务"

cleanup() {
  echo ""
  echo "正在停止服务..."
  kill ${BACKEND_PID:-} ${FRONTEND_PID:-} 2>/dev/null || true
}
trap cleanup EXIT INT TERM

(
  cd "$ROOT_DIR/backend"
  exec "$ROOT_DIR/.venv/bin/uvicorn" app.main:app --host 0.0.0.0 --port 8000 --reload
) &
BACKEND_PID=$!

(
  cd "$ROOT_DIR/frontend"
  exec pnpm dev
) &
FRONTEND_PID=$!

wait
