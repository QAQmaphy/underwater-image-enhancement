"""水下图像增强系统 · 纯绿色便携桌面应用入口 (Windows EXE / Linux 桌面应用通用).

纯绿色零残留保证:
1. 不写 Windows 注册表，不向 %APPDATA% / %LOCALAPPDATA% / %TEMP% 写入任何用户数据；
2. 强制将 WebView2 缓存、运行时临时目录及未保存预览图隔离在解压目录的 storage/ 内部；
3. 关闭软件窗口后自动优雅停止后台服务、释放 SQLite 文件锁，并彻底清空所有运行时临时缓存；
4. 删除解压后的文件夹即完成 100% 彻底卸载，无任何系统残留。
"""

from __future__ import annotations

import argparse
import inspect
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

sys.dont_write_bytecode = True

# 确保开发环境直接运行 `python backend/desktop_app.py` 时可导入 app 模块
if not getattr(sys, "frozen", False):
    _backend_dir = Path(__file__).resolve().parent
    if str(_backend_dir) not in sys.path:
        sys.path.insert(0, str(_backend_dir))

# PyInstaller 便携打包后，优先发现同级目录附带的 ffmpeg.exe，并将所有临时目录锁死在解压目录内
if getattr(sys, "frozen", False):
    _exe_dir = Path(sys.executable).resolve().parent
    os.environ["PATH"] = str(_exe_dir) + os.pathsep + os.environ.get("PATH", "")
    _portable_tmp = _exe_dir / "storage" / ".runtime_tmp"
    _portable_wv2 = _exe_dir / "storage" / ".webview2_cache"
    _portable_tmp.mkdir(parents=True, exist_ok=True)
    _portable_wv2.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(_portable_tmp)
    os.environ["TMP"] = str(_portable_tmp)
    os.environ["TMPDIR"] = str(_portable_tmp)
    os.environ["WEBVIEW2_USER_DATA_FOLDER"] = str(_portable_wv2)
    tempfile.tempdir = str(_portable_tmp)

import uvicorn

from app.core.config import PROJECT_ROOT, resolve_frontend_dist_dir, settings
from app.db.database import engine
from app.main import app


def find_available_port(preferred: int = 8000, max_tries: int = 30) -> int:
    for port in range(preferred, preferred + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("0.0.0.0", port))
                return port
            except OSError:
                continue
    raise RuntimeError("未能找到可用的本地监听端口")


def detect_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def wait_until_ready(url: str, timeout_sec: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.2)
    return False


def _launch_chromium_app_window(url: str) -> bool:
    """使用系统 Chrome/Chromium/Edge 以独立桌面应用窗口打开（无地址栏，关闭即退出）."""
    browser_bins = (
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "microsoft-edge",
        "brave-browser",
    )
    exe = None
    for name in browser_bins:
        found = shutil.which(name)
        if found:
            exe = found
            break
    if not exe:
        return False

    profile_dir = settings.storage_dir / ".app_window_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        exe,
        f"--app={url}",
        f"--user-data-dir={profile_dir}",
        "--window-size=1360,860",
        "--class=AquaVision",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    proc.wait()
    return True


def _launch_pywebview_window(url: str) -> bool:
    """使用 PyWebView 打开原生窗口，所有 WebView2 缓存严格限定在解压目录内并启用无痕模式."""
    try:
        wv2_dir = settings.storage_dir / ".webview2_cache"
        wv2_dir.mkdir(parents=True, exist_ok=True)
        os.environ["WEBVIEW2_USER_DATA_FOLDER"] = str(wv2_dir)

        import webview  # type: ignore

        webview.create_window(
            title=f"{settings.app_name} · AquaVision Studio",
            url=url,
            width=1360,
            height=860,
            min_size=(960, 640),
        )
        start_kwargs: dict = {}
        sig = inspect.signature(webview.start)
        if "private_mode" in sig.parameters:
            start_kwargs["private_mode"] = True
        if "storage_path" in sig.parameters:
            start_kwargs["storage_path"] = str(wv2_dir)
        webview.start(**start_kwargs)
        return True
    except Exception as exc:
        print(f"[提示] PyWebView 窗口未启用 ({exc})", flush=True)
        return False


def _clean_shutdown(server: uvicorn.Server, server_thread: threading.Thread) -> None:
    """优雅退出后端服务、释放 SQLite 文件句柄并清空所有运行时临时缓存."""
    server.should_exit = True
    server_thread.join(timeout=4.0)
    try:
        engine.dispose()
    except Exception:
        pass
    # 短暂等待 Windows WebView2 子进程彻底释放缓存文件夹句柄后再清理
    time.sleep(0.25)
    settings.cleanup_runtime_junk()


def main() -> None:
    parser = argparse.ArgumentParser(description="AquaVision 水下图像增强纯绿色桌面应用")
    parser.add_argument("--port", type=int, default=8000, help="优先监听端口（默认 8000）")
    parser.add_argument("--browser", action="store_true", help="使用系统默认浏览器标签页打开")
    parser.add_argument("--headless", action="store_true", help="仅启动服务不自动弹窗（适合服务器/测试）")
    args = parser.parse_args()

    # 启动前清理上次可能因强制断电遗留的临时缓存
    settings.cleanup_runtime_junk()
    settings.ensure_dirs()
    frontend_dist = resolve_frontend_dist_dir()
    if frontend_dist is None:
        print("[警告] 未检测到已构建的前端 dist 目录，请先运行 cd frontend && pnpm build")

    port = find_available_port(args.port)
    local_url = f"http://127.0.0.1:{port}"
    lan_ip = detect_lan_ip()
    lan_url = f"http://{lan_ip}:{port}"

    config = uvicorn.Config(
        app=app,
        host="0.0.0.0",
        port=port,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    print("=" * 60)
    print(f"  🌊 {settings.app_name} (AquaVision Studio v{settings.app_version})")
    print(f"  💻 本机访问地址: {local_url}")
    print(f"  📱 同 Wi-Fi 手机访问: {lan_url}")
    print(f"  📂 自定义测试图目录: {PROJECT_ROOT / 'datasets' / 'custom'}")
    print("=" * 60, flush=True)

    stop_event = threading.Event()

    def _handle_signal(_signum, _frame) -> None:
        stop_event.set()
        server.should_exit = True

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    try:
        if not wait_until_ready(local_url):
            print("[错误] 后端服务启动超时，请检查端口或日志。")
            sys.exit(1)

        if args.headless:
            while server_thread.is_alive() and not stop_event.is_set():
                stop_event.wait(0.3)
            return

        opened_window = False
        if not args.browser:
            if sys.platform.startswith("win"):
                opened_window = _launch_pywebview_window(local_url) or _launch_chromium_app_window(
                    local_url
                )
            else:
                opened_window = _launch_chromium_app_window(local_url) or _launch_pywebview_window(
                    local_url
                )

        if not opened_window:
            webbrowser.open(local_url)
            print("应用已在默认浏览器打开，关闭此窗口或按 Ctrl+C 停止服务...", flush=True)
            try:
                while server_thread.is_alive():
                    time.sleep(0.5)
            except KeyboardInterrupt:
                pass
    finally:
        _clean_shutdown(server, server_thread)


if __name__ == "__main__":
    main()
