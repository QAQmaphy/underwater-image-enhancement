#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# 在 Linux 本机一键构建【Windows 64位纯离线绿色便携压缩包】
# 产物: release/AquaVision-Windows-Portable.zip
#
# 特性:
#   - 100% 完全离线运行（内置官方 Windows Python 3.11 + 全套 win_amd64 依赖
#     + 已编译 Vue 3 前端 + ffmpeg.exe + 4 组真实 UIEB 样例 + U45 测试集）
#   - 100% 纯绿色零残留（不写注册表/AppData/Temp，关闭自动停服清空缓存，
#     删掉解压文件夹即彻底卸载）
#   - 无需借 Windows 电脑，无需 Wine，无需 GitHub Actions
# ==============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

CACHE_DIR="$ROOT_DIR/packaging/cache"
OUT_ROOT="$ROOT_DIR/release/AquaVision-Windows-Portable"
ZIP_OUT="$ROOT_DIR/release/AquaVision-Windows-Portable.zip"
PY_VER="3.11.9"
PY_EMBED_ZIP="$CACHE_DIR/python-${PY_VER}-embed-amd64.zip"
FFMPEG_EXE="$CACHE_DIR/ffmpeg.exe"

mkdir -p "$CACHE_DIR" "$ROOT_DIR/release"

echo "[1/6] 编译 Vue 3 前端（纯本地静态产物，零外部 CDN）..."
(cd frontend && pnpm build)

echo "[2/6] 准备官方 Windows 64 位便携 Python ${PY_VER}..."
if [ ! -f "$PY_EMBED_ZIP" ]; then
  curl -fL --retry 3 --connect-timeout 15 --max-time 180 \
    "https://mirrors.huaweicloud.com/python/${PY_VER}/python-${PY_VER}-embed-amd64.zip" \
    -o "$PY_EMBED_ZIP" || \
  curl -fL --retry 3 --connect-timeout 15 --max-time 180 \
    "https://www.python.org/ftp/python/${PY_VER}/python-${PY_VER}-embed-amd64.zip" \
    -o "$PY_EMBED_ZIP"
fi

echo "[3/6] 准备 Windows 离线视频编码器 ffmpeg.exe（如已缓存则跳过）..."
if [ ! -f "$FFMPEG_EXE" ]; then
  FFMPEG_ZIP="$CACHE_DIR/ffmpeg-win64.zip"
  echo "    正在下载 Windows 精简静态版 ffmpeg.exe..."
  if curl -fL --retry 3 --connect-timeout 15 --max-time 240 \
      "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" \
      -o "$FFMPEG_ZIP"; then
    python3 -c '
import zipfile, shutil
from pathlib import Path
zpath = Path("packaging/cache/ffmpeg-win64.zip")
dst = Path("packaging/cache/ffmpeg.exe")
with zipfile.ZipFile(zpath) as zf:
    for name in zf.namelist():
        if name.endswith("/bin/ffmpeg.exe"):
            with zf.open(name) as src, dst.open("wb") as out:
                shutil.copyfileobj(src, out)
            print("Extracted:", name, "->", dst)
            break
'
    rm -f "$FFMPEG_ZIP"
  else
    echo "    [警告] ffmpeg.exe 下载失败，将跳过（仍可离线增强图片，视频将使用 OpenCV 默认编码）"
    rm -f "$FFMPEG_ZIP"
  fi
fi

echo "[4/6] 组装纯绿色便携目录结构..."
rm -rf "$OUT_ROOT" "$ZIP_OUT"
mkdir -p "$OUT_ROOT/runtime/python/Lib/site-packages" \
         "$OUT_ROOT/backend" \
         "$OUT_ROOT/storage/samples" \
         "$OUT_ROOT/datasets/custom" \
         "$OUT_ROOT/weights"

python3 -c '
import zipfile
from pathlib import Path
with zipfile.ZipFile("'"$PY_EMBED_ZIP"'") as zf:
    zf.extractall("'"$OUT_ROOT/runtime/python"'")
'

# 配置 python311._pth 让嵌入式 Python 识别 Lib/site-packages 和 backend 模块
cat > "$OUT_ROOT/runtime/python/python311._pth" <<'EOF'
python311.zip
.
Lib/site-packages
../../backend
import site
EOF

if [ -f "$FFMPEG_EXE" ]; then
  cp "$FFMPEG_EXE" "$OUT_ROOT/runtime/ffmpeg.exe"
fi

echo "[5/6] 通过 uv 跨平台安装全套 Windows (win_amd64) Python 3.11 离线依赖..."
UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple uv pip install \
  --python-platform x86_64-pc-windows-msvc \
  --python-version 3.11 \
  --only-binary :all: \
  --target "$OUT_ROOT/runtime/python/Lib/site-packages" \
  "fastapi>=0.115.0" \
  "uvicorn[standard]>=0.32.0" \
  "python-multipart>=0.0.12" \
  "sqlalchemy>=2.0.36" \
  "pydantic>=2.9.0" \
  "pydantic-settings>=2.6.0" \
  "numpy>=1.26.4,<2.3" \
  "opencv-python-headless>=4.10.0.84" \
  "scipy>=1.14.0" \
  "scikit-image>=0.24.0" \
  "pillow>=10.4.0"

# 清理 site-packages 中的 __pycache__ 与无用测试目录以瘦身
find "$OUT_ROOT/runtime/python/Lib/site-packages" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

echo "[6/6] 复制项目源码、前端静态产物、内置样例与 Windows 零黑框启动器..."
cp -r frontend/dist "$OUT_ROOT/frontend_dist"
cp -r backend/app "$OUT_ROOT/backend/app"
cp backend/desktop_app.py "$OUT_ROOT/backend/desktop_app.py"
find "$OUT_ROOT/backend" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

if [ -d "backend/storage/samples" ]; then
  cp -r backend/storage/samples/* "$OUT_ROOT/storage/samples/"
fi
if [ -d "datasets/U45" ]; then
  cp -r datasets/U45 "$OUT_ROOT/datasets/U45"
fi

# 生成静默无黑框双击启动器（Windows 双击即弹独立窗口，不残留终端）
cat > "$OUT_ROOT/启动AquaVision.bat" <<'EOF'
@echo off
chcp 65001 >nul
set "APP_DIR=%~dp0"
set "UIE_PORTABLE=1"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONNOUSERSITE=1"
start "" /D "%APP_DIR%" "%APP_DIR%runtime\python\pythonw.exe" "%APP_DIR%backend\desktop_app.py"
EOF

# 生成带日志窗口的备用启动器（方便查看手机局域网地址或排查极端环境）
cat > "$OUT_ROOT/调试启动(显示局域网地址与日志).bat" <<'EOF'
@echo off
chcp 65001 >nul
set "APP_DIR=%~dp0"
set "UIE_PORTABLE=1"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONNOUSERSITE=1"
cd /d "%APP_DIR%"
"%APP_DIR%runtime\python\python.exe" "%APP_DIR%backend\desktop_app.py"
if errorlevel 1 pause
EOF

cat > "$OUT_ROOT/使用说明.txt" <<'EOF'
AquaVision 水下图像增强系统 —— Windows 纯离线绿色便携版
========================================================

1. 完全离线 · 解压即用
   - 解压整个压缩包后，即使电脑彻底断网，直接双击【启动AquaVision.bat】即可打开独立桌面应用窗口。
   - 已内置全部运行环境（Python 3.11 + OpenCV + SciPy + scikit-image + FFmpeg + 前端界面 + 样例与 U45 测试集），
     无需安装任何软件，无需配置任何环境。
   - 如需在黑框查看启动日志或局域网地址，可双击【调试启动(显示局域网地址与日志).bat】。

2. 纯绿色零残留 · 删文件夹即彻底卸载
   - 不写入 Windows 注册表，不向 C:\Users\...\AppData 或系统 Temp 目录写入任何垃圾。
   - 关闭应用窗口后，后台服务自动退出并释放全部文件占用，同时自动清空所有临时缓存与未保存预览图。
   - 不再使用时，直接删除解压后的整个文件夹即完成 100% 彻底删除。

3. 快捷添加自己的水下测试图
   - 把图片放入本目录的 datasets\custom\ 文件夹，打开软件点「从快捷测试库选图」->「自定义测试图库」即可立即选用。
EOF

# 将 Windows 批处理与说明文本转为标准 CRLF 换行（避免旧版 Windows 记事本/CMD 乱行）
python3 -c '
from pathlib import Path
root = Path("'"$OUT_ROOT"'")
for name in ("启动AquaVision.bat", "调试启动(显示局域网地址与日志).bat", "使用说明.txt"):
    p = root / name
    text = p.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\n", "\r\n")
    # .bat 文件用无 BOM UTF-8，使用说明用 UTF-8 BOM 方便 Windows 记事本直接正常显示中文
    enc = "utf-8-sig" if name.endswith(".txt") else "utf-8"
    p.write_text(text, encoding=enc)
'

echo "正在压缩为最终可分发 ZIP 包..."
(cd "$ROOT_DIR/release" && python3 -c '
import os, zipfile
from pathlib import Path
src = Path("AquaVision-Windows-Portable")
dst = Path("AquaVision-Windows-Portable.zip")
with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for path in sorted(src.rglob("*")):
        if path.is_file():
            zf.write(path, path.as_posix())
print(f"Created {dst} ({dst.stat().st_size / (1024*1024):.1f} MB)")
')

du -sh "$OUT_ROOT" "$ZIP_OUT"
echo "✅ Windows 纯离线绿色便携包构建完成: $ZIP_OUT"
