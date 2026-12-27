import os
import shutil
import sys
from pathlib import Path

from pydantic_settings import BaseSettings


def _detect_paths() -> tuple[Path, Path, Path, Path]:
    """统一兼容开发模式、PyInstaller 打包模式与 Windows 绿色便携模式.

    返回: (project_root, resource_dir, storage_dir, weights_dir)
    - PyInstaller frozen: 只读资源在 _MEIPASS，可写数据在 exe 同级目录
    - 绿色便携模式 (UIE_PORTABLE=1): 所有数据与配置统一在便携包根目录，彻底与系统目录隔离
    - 开发模式: storage 位于 backend/storage，datasets 位于项目根目录
    """
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        meipass = Path(getattr(sys, "_MEIPASS", exe_dir)).resolve()
        return exe_dir, meipass, exe_dir / "storage", exe_dir / "weights"

    backend_dir = Path(__file__).resolve().parents[2]
    project_root = backend_dir.parent

    if os.environ.get("UIE_PORTABLE") == "1" or (project_root / "runtime" / "python").is_dir():
        return project_root, project_root, project_root / "storage", project_root / "weights"

    return project_root, project_root, backend_dir / "storage", backend_dir / "weights"


PROJECT_ROOT, RESOURCE_DIR, DEFAULT_STORAGE_DIR, DEFAULT_WEIGHTS_DIR = _detect_paths()
BACKEND_DIR = PROJECT_ROOT / "backend" if not getattr(sys, "frozen", False) else PROJECT_ROOT


def resolve_frontend_dist_dir() -> Path | None:
    """定位已编译的前端 dist 目录（优先打包资源目录，其次开发目录 frontend/dist）."""
    candidates = [
        RESOURCE_DIR / "frontend_dist",
        PROJECT_ROOT / "frontend_dist",
        PROJECT_ROOT / "frontend" / "dist",
    ]
    for cand in candidates:
        if (cand / "index.html").is_file():
            return cand
    return None


class Settings(BaseSettings):
    app_name: str = "水下图像增强系统"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"

    storage_dir: Path = DEFAULT_STORAGE_DIR
    uploads_dir: Path = DEFAULT_STORAGE_DIR / "uploads"
    outputs_dir: Path = DEFAULT_STORAGE_DIR / "outputs"
    videos_dir: Path = DEFAULT_STORAGE_DIR / "videos"
    exports_dir: Path = DEFAULT_STORAGE_DIR / "exports"
    samples_dir: Path = DEFAULT_STORAGE_DIR / "samples"
    temp_preview_dir: Path = DEFAULT_STORAGE_DIR / "temp_preview"
    weights_dir: Path = DEFAULT_WEIGHTS_DIR

    database_path: Path = DEFAULT_STORAGE_DIR / "underwater.db"
    max_image_pixels: int = 4096 * 4096
    max_video_frames: int = 3600

    model_config = {"env_prefix": "UIE_"}

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path}"

    def ensure_dirs(self) -> None:
        for directory in (
            self.storage_dir,
            self.uploads_dir,
            self.outputs_dir,
            self.videos_dir,
            self.exports_dir,
            self.samples_dir,
            self.temp_preview_dir,
            self.weights_dir,
            PROJECT_ROOT / "datasets" / "custom",
        ):
            directory.mkdir(parents=True, exist_ok=True)

    def cleanup_stale_temp_previews(self, max_age_seconds: int = 3600) -> int:
        """清理服务器常驻期间超过指定时长的临时预览文件，防止滑块调参长期占满磁盘."""
        import time

        if not self.temp_preview_dir.exists():
            return 0
        now = time.time()
        removed = 0
        for item in self.temp_preview_dir.iterdir():
            if not item.is_file():
                continue
            try:
                if now - item.stat().st_mtime >= max_age_seconds:
                    item.unlink(missing_ok=True)
                    removed += 1
            except OSError:
                continue
        return removed

    def cleanup_runtime_junk(self) -> None:
        """退出应用时自动清理所有运行时临时缓存与未保存预览图，确保零垃圾残留."""
        import time

        junk_dirs = (
            self.temp_preview_dir,
            self.storage_dir / ".runtime_tmp",
            self.storage_dir / ".webview2_cache",
            self.storage_dir / ".app_window_profile",
        )
        for attempt in range(3):
            remaining = False
            for junk_dir in junk_dirs:
                if junk_dir.exists():
                    shutil.rmtree(junk_dir, ignore_errors=True)
                    if junk_dir.exists():
                        remaining = True
            if not remaining:
                break
            time.sleep(0.25 * (attempt + 1))

    def to_storage_url(self, file_path: Path | str | None) -> str | None:
        if not file_path:
            return None
        path = Path(file_path).resolve()
        storage_root = self.storage_dir.resolve()
        try:
            rel = path.relative_to(storage_root)
            return f"/storage/{rel.as_posix()}"
        except ValueError:
            return None


settings = Settings()
settings.ensure_dirs()
