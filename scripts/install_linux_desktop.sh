#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ICON_PATH="$ROOT_DIR/packaging/aquavision.svg"
EXEC_PATH="$ROOT_DIR/scripts/run_desktop.sh"

DESKTOP_FILE_CONTENT="[Desktop Entry]
Version=1.0
Type=Application
Name=水下图像增强系统 (AquaVision)
GenericName=AquaVision Studio
Comment=基于多传统算法与深度学习预留架构的水下图像增强桌面应用
Exec=\"$EXEC_PATH\"
Path=$ROOT_DIR
Icon=$ICON_PATH
Terminal=false
Categories=Graphics;2DGraphics;
Keywords=underwater;image;enhancement;AquaVision;水下;图像增强;
StartupWMClass=AquaVision
StartupNotify=true
"

# 1. 安装到系统应用程序菜单（开始菜单 / 搜索栏直接可搜）
APP_MENU_DIR="$HOME/.local/share/applications"
mkdir -p "$APP_MENU_DIR"
printf "%s" "$DESKTOP_FILE_CONTENT" > "$APP_MENU_DIR/aquavision.desktop"
chmod +x "$APP_MENU_DIR/aquavision.desktop"

# 2. 同步创建桌面图标（兼容中文桌面目录 ~/桌面 与英文 ~/Desktop）
DESKTOP_DIR=""
if [ -d "$HOME/桌面" ]; then
  DESKTOP_DIR="$HOME/桌面"
elif [ -d "$HOME/Desktop" ]; then
  DESKTOP_DIR="$HOME/Desktop"
fi

if [ -n "$DESKTOP_DIR" ]; then
  printf "%s" "$DESKTOP_FILE_CONTENT" > "$DESKTOP_DIR/AquaVision.desktop"
  chmod +x "$DESKTOP_DIR/AquaVision.desktop"
  # KDE Plasma / gio 信任标记，确保双击直接启动而不是弹文本编辑器
  if command -v gio >/dev/null 2>&1; then
    gio set "$DESKTOP_DIR/AquaVision.desktop" metadata::trusted true 2>/dev/null || true
  fi
fi

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APP_MENU_DIR" 2>/dev/null || true
fi

echo "✅ 已安装桌面快捷应用！"
echo "   - 应用菜单: $APP_MENU_DIR/aquavision.desktop"
if [ -n "$DESKTOP_DIR" ]; then
  echo "   - 桌面图标: $DESKTOP_DIR/AquaVision.desktop"
fi
