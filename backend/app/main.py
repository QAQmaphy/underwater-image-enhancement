import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import datasets, enhance, history, system, tasks
from app.core.config import PROJECT_ROOT, resolve_frontend_dist_dir, settings
from app.db.database import init_db
from app.services.samples import ensure_sample_assets


async def _periodic_temp_cleanup(interval_seconds: int = 1800, max_age_seconds: int = 3600) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        settings.cleanup_stale_temp_previews(max_age_seconds=max_age_seconds)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    init_db()
    ensure_sample_assets()
    settings.cleanup_stale_temp_previews()
    cleanup_task = asyncio.create_task(_periodic_temp_cleanup())
    try:
        yield
    finally:
        cleanup_task.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup_task


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="基于多传统算法与可扩展深度学习插件架构的水下图像增强系统后端 API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system.router, prefix=settings.api_prefix, tags=["系统与算法"])
app.include_router(datasets.router, prefix=settings.api_prefix, tags=["快捷测试图库"])
app.include_router(enhance.router, prefix=settings.api_prefix, tags=["图像增强与对比"])
app.include_router(tasks.router, prefix=settings.api_prefix, tags=["批处理与视频任务"])
app.include_router(history.router, prefix=settings.api_prefix, tags=["历史记录与导出"])

app.mount("/storage", StaticFiles(directory=str(settings.storage_dir)), name="storage")
datasets_root = PROJECT_ROOT / "datasets"
datasets_root.mkdir(parents=True, exist_ok=True)
app.mount("/datasets", StaticFiles(directory=str(datasets_root)), name="datasets")


@app.get("/health", tags=["健康检查"])
def health_check() -> dict:
    return {"status": "ok", "app": settings.app_name, "version": settings.app_version}


# 单端口桌面/便携交付模式：自动托管已构建的 Vue 3 前端 dist 静态资源与 SPA 路由
_frontend_dist = resolve_frontend_dist_dir()
if _frontend_dist is not None:
    _assets_dir = _frontend_dist / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="frontend-assets")

    _index_html = _frontend_dist / "index.html"
    _reserved_prefixes = ("api/", "storage/", "datasets/", "docs", "redoc", "openapi.json", "health")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if any(full_path == p or full_path.startswith(p) for p in _reserved_prefixes):
            raise HTTPException(status_code=404, detail="Not Found")
        if full_path:
            candidate = (_frontend_dist / Path(full_path)).resolve()
            if _frontend_dist.resolve() in candidate.parents and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(_index_html)
