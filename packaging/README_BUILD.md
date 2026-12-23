# 电脑独立桌面应用打包指南（Windows `.exe` / Linux 可执行程序）

项目已支持将 **Vue 3 前端 + FastAPI 后端 + OpenCV/SciPy 增强引擎** 打包为**双击即开的独立桌面软件**（基于 `PyWebView + PyInstaller`），打开后弹出原生软件窗口，无需安装 Python 或 Node.js，也无需手动开黑框。

---

## 方式一：零配置 GitHub Actions 云端自动编出 Windows `.exe`（最推荐，Linux/Mac 用户零门槛）

仓库已内置自动化流水线 `.github/workflows/build-windows-exe.yml`，无需借 Windows 电脑：

1. 将本项目推送到你自己的 GitHub 仓库（公开或私有仓库均可，每月均有免费额度）；
2. 打开 GitHub 仓库顶部 **Actions** → 左侧选择 **Build Windows Desktop App (.exe)** → 点击右侧 **Run workflow**；
3. 等待约 4～6 分钟构建完成，进入本次运行记录底部 **Artifacts**，下载 **`AquaVision-Windows-x64.zip`**（已自动内置 `AquaVision.exe`、`ffmpeg.exe` 与 U45 真实测试图库）；
4. 发给任意 Windows 组员或老师，解压后**双击 `AquaVision.exe`** 即可直接使用！

---

## 方式二：在任意 Windows 电脑上本地双击打包

如果组员使用的是 Windows 电脑，也可以直接在其电脑本地编译：

1. 将整个项目代码发给 Windows 组员（电脑需有 Node.js+pnpm 与 `uv`）；
2. 进入 `packaging/` 目录，**双击运行 `build_windows_exe.bat`**；
3. 脚本自动完成前端编译 + Python 依赖安装 + PyInstaller 打包，成品输出在 `dist\AquaVision\AquaVision.exe`。

---

## 方式三：当前 Linux 电脑一键运行或本地打包

- **开发机直接单端口运行**（自动托管已打包前端，只占 1 个端口）：
  ```bash
  ./scripts/run_desktop.sh
  ```
- **打包为 Linux 独立可执行目录**：
  ```bash
  ./scripts/build_linux_app.sh
  # 启动成品：
  ./dist/AquaVision/AquaVision
  ```
