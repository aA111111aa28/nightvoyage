"""夜航 · 世界书 桌面启动器。

- 双击 exe：在本机起一个只监听 127.0.0.1 的 Streamlit 服务，再用自带的原生
  WebView2 窗口（desktop_host/NightVoyageWindow.exe）显示；不弹浏览器，
  没有地址栏、标签栏，也不依赖 pythonnet。
- 开发时：`.venv311\\Scripts\\python.exe run_desktop.py` 同样会开独立窗口。
- 保留 `DND_NO_BROWSER=1`：只起服务、不开窗，供自动化冒烟使用。
- 存档与设置都落在 exe（或仓库）同目录的 data/ 下，拷走整个目录即可迁移。
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

APP_TITLE = "夜航 · 世界书"
DEFAULT_PORT = 8603
MUTEX_NAME = "Local\\NightVoyageWorldbook"

_MUTEX_HANDLE = None


def _frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _base_dir() -> Path:
    """exe 所在目录（打包后）或仓库根目录（开发时）。"""
    if _frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _resource(name: str) -> Path:
    """只读资源目录：打包后在 _MEIPASS，开发时就在仓库根目录。"""
    if _frozen():
        return Path(getattr(sys, "_MEIPASS")) / name
    return Path(__file__).resolve().parent / name


def _prepare() -> tuple[Path, Path]:
    base = _base_dir()
    os.chdir(base)  # data/ 落点与存档都相对 exe 目录
    os.environ.setdefault("STREAMLIT_GLOBAL_DEVELOPMENT_MODE", "false")
    os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    os.environ.setdefault("STREAMLIT_SERVER_HEADLESS", "true")
    os.environ.setdefault("STREAMLIT_SERVER_FILE_WATCHER_TYPE", "none")
    app_path = _resource("app_world.py")
    src_path = _resource("src")
    if src_path.is_dir():
        sys.path.insert(0, str(src_path))
    return base, app_path


def _port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _pick_port(preferred: int) -> int:
    """优先用指定端口；被占用时顺延，避免用户看到端口冲突报错。"""
    for port in range(preferred, preferred + 20):
        if _port_is_free(port):
            return port
    raise RuntimeError("本机找不到可用端口（%d 起连续 20 个都被占用）。" % preferred)


def _streamlit_argv(app_path: Path, port: int) -> list[str]:
    return [
        "streamlit",
        "run",
        str(app_path),
        "--server.headless=true",
        "--server.port=" + str(port),
        "--server.address=127.0.0.1",
        "--server.fileWatcherType=none",
        "--browser.gatherUsageStats=false",
        "--global.developmentMode=false",
        "--client.toolbarMode=minimal",
    ]


def _ensure_std_streams() -> None:
    """无控制台窗口时标准输出可能不可用；重定向到 data/headless.log，避免 Streamlit 启动报 Errno 22。"""
    bad = False
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name, None)
        if stream is None:
            bad = True
            break
        try:
            stream.write("")
            stream.flush()
        except Exception:  # noqa: BLE001
            bad = True
            break
    if not bad:
        return
    try:
        data = _base_dir() / "data"
        data.mkdir(parents=True, exist_ok=True)
        log = open(data / "headless.log", "a", encoding="utf-8", errors="replace")
        sys.stdout = log
        sys.stderr = log
    except Exception:  # noqa: BLE001
        pass


def _run_streamlit(app_path: Path, port: int) -> int:
    _ensure_std_streams()
    from streamlit.web import cli as stcli

    sys.argv = _streamlit_argv(app_path, port)
    try:
        stcli.main()
    except SystemExit as exc:  # Streamlit 有些退出路径会直接 sys.exit
        return int(exc.code or 0) if isinstance(exc.code, int) else 0
    return 0


def _log_tail(base: Path, limit: int = 1600) -> str:
    path = base / "data" / "server.log"
    if not path.exists():
        return ""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return text[-limit:].strip()


def _alert(message: str) -> None:
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, APP_TITLE, 0x10)
            return
        except Exception:  # noqa: BLE001 - 弹窗失败就退回 stderr
            pass
    print(message, file=sys.stderr)


def _acquire_single_instance() -> bool:
    """Windows 命名互斥量：同一时间只开一个桌面窗口，避免两份服务争同一个 data/。"""
    global _MUTEX_HANDLE
    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        if not handle:
            return True  # 拿不到互斥量时不挡用户启动
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(ctypes.c_void_p(handle))
            return False
        _MUTEX_HANDLE = handle
        return True
    except Exception:  # noqa: BLE001
        return True


def _spawn_server(base: Path, app_path: Path, port: int) -> tuple[subprocess.Popen, object]:
    env = os.environ.copy()
    env["DND_SERVER_ONLY"] = "1"
    env["DND_PORT"] = str(port)
    env["STREAMLIT_SERVER_HEADLESS"] = "true"
    env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    env["STREAMLIT_GLOBAL_DEVELOPMENT_MODE"] = "false"
    env["STREAMLIT_SERVER_FILE_WATCHER_TYPE"] = "none"
    if _frozen():
        cmd = [sys.executable, "--server-only"]
    else:
        cmd = [sys.executable, str(Path(__file__).resolve()), "--server-only"]
    data_dir = base / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    log_file = open(data_dir / "server.log", "ab", buffering=0)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(
        cmd,
        cwd=str(base),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        creationflags=flags,
    )
    return proc, log_file


def _wait_health(base: Path, port: int, proc: subprocess.Popen, timeout: float = 90.0) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = "http://127.0.0.1:%d/_stcore/health" % port
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("本地服务提前退出（code=%s）。\n%s" % (proc.returncode, _log_tail(base)))
        try:
            with opener.open(url, timeout=1.5) as resp:
                if resp.status == 200:
                    return
        except (urllib.error.URLError, OSError, ValueError):
            pass
        time.sleep(0.35)
    raise RuntimeError("本地服务启动超时（%d 秒）。\n%s" % (int(timeout), _log_tail(base)))


def _note_launcher(base: Path, text: str) -> None:
    try:
        data = base / "data"
        data.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(data / "launcher.log", "a", encoding="utf-8", errors="replace") as fh:
            fh.write("[%s] %s\n" % (stamp, text))
    except OSError:
        pass


def _find_window_host() -> Path | None:
    """原生 WebView2 窗口程序：打包后在 _internal/window，开发时在 desktop_host/bin。"""
    candidates: list[Path] = []
    if _frozen():
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        candidates.append(meipass / "window" / "NightVoyageWindow.exe")
        candidates.append(Path(sys.executable).resolve().parent / "window" / "NightVoyageWindow.exe")
    else:
        candidates.append(Path(__file__).resolve().parent / "desktop_host" / "bin" / "NightVoyageWindow.exe")
    for path in candidates:
        if path.is_file():
            return path
    return None


def _run_window_process(cmd: list[str], cwd: Path, base: Path) -> int:
    """启动窗口进程并守护；DND_SMOKE_SECONDS 用于自动冒烟。"""
    started = time.monotonic()
    _note_launcher(base, "启动窗口 %s" % cmd[0])
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
    )
    try:
        smoked = False
        try:
            smoke = float(os.environ.get("DND_SMOKE_SECONDS", "0") or 0)
        except ValueError:
            smoke = 0.0
        if smoke > 0:
            time.sleep(smoke)
            if proc.poll() is None:
                proc.terminate()
                smoked = True
        try:
            rc = proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
            rc = proc.wait(timeout=5)
        _note_launcher(base, "窗口进程退出 code=%s，用时 %.1fs" % (rc, time.monotonic() - started))
        if smoked:
            return 0
        return rc if rc is not None else 0
    finally:
        if proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                try:
                    proc.kill()
                except Exception:  # noqa: BLE001
                    pass


def _open_window(url: str, base: Path, server: subprocess.Popen, port: int) -> int:
    """等本地服务健康后，用自带原生 WebView2 窗口显示。

    只使用随包的原生窗口程序，不调用 Edge/Chrome/系统默认浏览器。
    返回窗口进程退出码；缺少窗口程序或异常退出时抛出 RuntimeError，由 main() 弹窗说明。
    """
    _wait_health(base, port, server)
    host = _find_window_host()
    if host is None:
        raise RuntimeError("找不到原生窗口程序 NightVoyageWindow.exe。请重新解压完整压缩包，不要单独拷贝 exe。")
    profile = base / "data" / "webview"
    profile.mkdir(parents=True, exist_ok=True)
    icon = _resource("static/world/app.ico")
    cmd = [str(host), url, APP_TITLE, str(profile), str(icon) if icon.is_file() else ""]
    rc = _run_window_process(cmd, host.parent, base)
    if rc != 0:
        raise RuntimeError("原生窗口异常退出（code=%s）。请查看 data/launcher.log 与 data/server.log。" % rc)
    return rc


def _stop_server(proc: subprocess.Popen | None, log_file: object | None) -> None:
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:
                pass
    if log_file is not None:
        try:
            log_file.close()
        except Exception:  # noqa: BLE001
            pass


def main() -> int:
    base, app_path = _prepare()
    port = _pick_port(int(os.environ.get("DND_PORT", DEFAULT_PORT)))

    # 只起服务：打包时给桌面前端当子进程，或自动化冒烟时使用。
    if os.environ.get("DND_SERVER_ONLY") == "1" or os.environ.get("DND_NO_BROWSER") == "1":
        return _run_streamlit(app_path, port)

    if not _acquire_single_instance():
        _alert("夜航 · 世界书 已经在运行中。\n请切换到已打开的窗口；如果看不到，请检查任务栏。")
        return 0

    server: subprocess.Popen | None = None
    log_file: object | None = None
    try:
        server, log_file = _spawn_server(base, app_path, port)
        rc = _open_window("http://127.0.0.1:%d/" % port, base, server, port)
        return 0 if rc == 0 else 1
    except Exception as exc:  # noqa: BLE001 - 桌面程序必须给出人话提示
        _alert("启动失败：%s\n\n日志在 data/server.log。\n\n%s" % (exc, _log_tail(base, 800)))
        return 1
    finally:
        _stop_server(server, log_file)


if __name__ == "__main__":
    sys.exit(main())
