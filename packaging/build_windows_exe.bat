@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ============================================================
echo   AquaVision 水下图像增强系统 - Windows 独立应用一键打包脚本
echo ============================================================
echo.

cd /d "%~dp0\.."

where uv >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 uv，请先在 PowerShell 安装 uv:
    echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    pause
    exit /b 1
)

where pnpm >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 pnpm，请先安装 Node.js 并执行: npm install -g pnpm
    pause
    exit /b 1
)

echo [1/4] 正在编译 Vue 3 前端静态产物...
pushd frontend
call pnpm install --registry=https://registry.npmmirror.com
if errorlevel 1 (popd & pause & exit /b 1)
call pnpm build
if errorlevel 1 (popd & pause & exit /b 1)
popd

echo.
echo [2/4] 正在同步 Python 3.11 运行与打包依赖...
set UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
call uv sync --python 3.11 --extra desktop
if errorlevel 1 (pause & exit /b 1)

echo.
echo [3/4] 正在通过 PyInstaller 生成 AquaVision.exe 独立桌面程序...
call uv run pyinstaller --clean --noconfirm packaging\AquaVision.spec
if errorlevel 1 (pause & exit /b 1)

echo.
echo [4/4] 正在整理分发目录并附带测试图库...
if not exist "dist\AquaVision\datasets\custom" mkdir "dist\AquaVision\datasets\custom"
if exist "datasets\U45" (
    xcopy /E /I /Y "datasets\U45" "dist\AquaVision\datasets\U45" >nul
)
if exist "backend\storage\samples" (
    xcopy /E /I /Y "backend\storage\samples" "dist\AquaVision\storage\samples" >nul
)
if exist "packaging\使用说明.txt" (
    copy /Y "packaging\使用说明.txt" "dist\AquaVision\使用说明.txt" >nul
)

echo.
echo ============================================================
echo   ✅ 打包成功！成品目录: dist\AquaVision\
echo   双击 dist\AquaVision\AquaVision.exe 即可直接运行！
echo   （可将整个 dist\AquaVision 文件夹打成 ZIP 发给组员或老师）
echo ============================================================
pause
