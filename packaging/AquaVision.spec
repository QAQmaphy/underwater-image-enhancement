# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：将 AquaVision 后端 + 已构建 Vue 3 前端打包为独立桌面应用.

运行方式（项目根目录）:
    uv run pyinstaller --clean --noconfirm packaging/AquaVision.spec
"""

from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIST = ROOT / "frontend" / "dist"

if not (FRONTEND_DIST / "index.html").is_file():
    raise FileNotFoundError(
        f"未找到前端构建产物 {FRONTEND_DIST}，请先运行: cd frontend && pnpm build"
    )

datas = [
    (str(FRONTEND_DIST), "frontend_dist"),
]

# 仅收集运行必需的隐藏子模块，保证 FastAPI / Uvicorn / SQLAlchemy / scikit-image 稳定运行
hiddenimports = (
    collect_submodules("uvicorn")
    + collect_submodules("app")
    + [
        "multipart",
        "python_multipart",
        "sqlalchemy.dialects.sqlite",
        "skimage.metrics",
        "skimage.metrics._structural_similarity",
        "skimage.metrics.simple_metrics",
        "scipy.ndimage",
        "scipy.signal",
        "webview",
    ]
)

# pywebview 在 Windows 需要附加 WebView2 托管 DLL 资源
try:
    datas += collect_data_files("webview")
except Exception:
    pass

block_cipher = None

a = Analysis(
    [str(BACKEND_DIR / "desktop_app.py")],
    pathex=[str(BACKEND_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "pytest",
        "IPython",
        "jupyter",
        "notebook",
        "torch",
        "torchvision",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Windows 下隐藏黑框控制台 (console=False)，Linux 下保留终端输出便于查看局域网地址
is_windows = sys.platform.startswith("win")

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AquaVision",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=not is_windows,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AquaVision",
)
