# ==============================================================================
# AquaVision Studio — Multi-Stage Production Dockerfile
# Stage 1: Build Vue 3 + Vite static frontend (zero external runtime CDN)
# Stage 2: Python 3.11 + OpenCV + SciPy + scikit-image + FFmpeg single-port app
# ==============================================================================

ARG NODE_IMAGE=node:22-alpine
ARG PYTHON_IMAGE=python:3.11-slim

# ---------- Stage 1: Frontend Static Build ----------
FROM ${NODE_IMAGE} AS frontend-builder

ARG NPM_REGISTRY=https://registry.npmmirror.com

WORKDIR /build/frontend

RUN npm install -g pnpm@12 --registry="${NPM_REGISTRY}" \
    && pnpm config set registry "${NPM_REGISTRY}"

COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

COPY frontend/ ./
RUN pnpm build


# ---------- Stage 2: Backend + Static SPA Runtime ----------
FROM ${PYTHON_IMAGE} AS runtime

ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ARG APT_MIRROR=mirrors.tuna.tsinghua.edu.cn

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    TZ=Asia/Shanghai \
    PATH="/app/.venv/bin:${PATH}"

# Install minimal runtime deps (ffmpeg for H.264 video output, curl for healthcheck)
RUN if [ -n "${APT_MIRROR}" ]; then \
      if [ -f /etc/apt/sources.list.d/debian.sources ]; then \
        sed -i "s|deb.debian.org|${APT_MIRROR}|g; s|security.debian.org|${APT_MIRROR}|g" /etc/apt/sources.list.d/debian.sources; \
      elif [ -f /etc/apt/sources.list ]; then \
        sed -i "s|deb.debian.org|${APT_MIRROR}|g; s|security.debian.org|${APT_MIRROR}|g" /etc/apt/sources.list; \
      fi; \
    fi \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
       ffmpeg \
       libglib2.0-0 \
       libgomp1 \
       curl \
       tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install locked Python runtime dependencies via uv (excludes dev/desktop/dl extras)
RUN pip install --no-cache-dir -i "${PIP_INDEX_URL}" uv

COPY pyproject.toml uv.lock ./
RUN UV_DEFAULT_INDEX="${PIP_INDEX_URL}" uv sync --frozen --no-dev --no-install-project

# Copy backend code, compiled frontend SPA, and real UIEB sample seed assets
COPY backend/app /app/backend/app
COPY backend/storage/samples /app/sample_seed
COPY --from=frontend-builder /build/frontend/dist /app/frontend/dist

RUN mkdir -p /app/backend/storage /app/backend/weights /app/datasets/custom

WORKDIR /app/backend

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

# Keep --workers 1 so in-process async batch/video task state & SQLite stay consistent
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips=*"]
