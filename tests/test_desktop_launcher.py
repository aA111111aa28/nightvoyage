"""桌面启动器的最小回归：端口顺延、Streamlit 参数、只监听本机。"""

from __future__ import annotations

import run_desktop as rd


def test_streamlit_argv_binds_localhost_and_disables_browser() -> None:
    argv = rd._streamlit_argv(rd.Path("app_world.py"), 8617)
    assert argv[:3] == ["streamlit", "run", "app_world.py"]
    assert "--server.headless=true" in argv
    assert "--server.address=127.0.0.1" in argv
    assert "--server.port=8617" in argv
    assert "--client.toolbarMode=minimal" in argv
    assert "--server.fileWatcherType=none" in argv


def test_pick_port_skips_busy_ports(monkeypatch) -> None:
    def fake_free(port: int) -> bool:
        return port not in (8603, 8604)

    monkeypatch.setattr(rd, "_port_is_free", fake_free)
    assert rd._pick_port(8603) == 8605


def test_pick_port_uses_preferred_when_free(monkeypatch) -> None:
    monkeypatch.setattr(rd, "_port_is_free", lambda port: True)
    assert rd._pick_port(8603) == 8603


def test_find_window_host_prefers_bundled_native_window(tmp_path, monkeypatch) -> None:
    host = tmp_path / "window" / "NightVoyageWindow.exe"
    host.parent.mkdir(parents=True)
    host.write_bytes(b"MZ")
    monkeypatch.setattr(rd, "_frozen", lambda: True)
    monkeypatch.setattr(rd.sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(rd.sys, "executable", str(tmp_path / "夜航世界书.exe"))
    assert rd._find_window_host() == host


def test_find_window_host_uses_repo_bin_in_dev(tmp_path, monkeypatch) -> None:
    repo = tmp_path / "repo"
    host = repo / "desktop_host" / "bin" / "NightVoyageWindow.exe"
    host.parent.mkdir(parents=True)
    host.write_bytes(b"MZ")
    monkeypatch.setattr(rd, "_frozen", lambda: False)
    monkeypatch.setattr(rd, "__file__", str(repo / "run_desktop.py"))
    assert rd._find_window_host() == host


def test_native_window_smoke_termination_counts_as_success(tmp_path, monkeypatch) -> None:
    class FakeProc:
        terminated = False

        def poll(self):
            return 1 if self.terminated else None

        def terminate(self):
            self.terminated = True

        def wait(self, timeout=None):
            return 1

        def kill(self):
            self.terminated = True

    fake = FakeProc()
    monkeypatch.setattr(rd.subprocess, "Popen", lambda *a, **k: fake)
    monkeypatch.setenv("DND_SMOKE_SECONDS", "0.01")
    assert rd._run_window_process(["NightVoyageWindow.exe"], tmp_path, tmp_path) == 0
    assert fake.terminated is True


def test_native_window_nonzero_exit_is_reported(tmp_path, monkeypatch) -> None:
    class FakeProc:
        def poll(self):
            return 3

        def terminate(self):
            pass

        def wait(self, timeout=None):
            return 3

        def kill(self):
            pass

    monkeypatch.setattr(rd.subprocess, "Popen", lambda *a, **k: FakeProc())
    monkeypatch.setenv("DND_SMOKE_SECONDS", "0")
    assert rd._run_window_process(["NightVoyageWindow.exe"], tmp_path, tmp_path) == 3


def test_launcher_has_no_browser_fallback_paths() -> None:
    """桌面版只走自带原生窗口，不再尝试 Edge/Chrome 或系统默认浏览器。"""
    for name in ("_find_app_browser", "_open_edge_window", "_open_fallback"):
        assert not hasattr(rd, name)


def test_missing_native_window_raises_without_fallback(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(rd, "_wait_health", lambda *a, **k: None)
    monkeypatch.setattr(rd, "_find_window_host", lambda: None)
    try:
        rd._open_window("http://127.0.0.1:1/", tmp_path, object(), 1)
    except RuntimeError as exc:
        assert "NightVoyageWindow.exe" in str(exc)
    else:
        raise AssertionError("缺少原生窗口程序时应直接报错，而不是回退浏览器")


def test_native_window_nonzero_exit_raises_from_open_window(tmp_path, monkeypatch) -> None:
    host = tmp_path / "window" / "NightVoyageWindow.exe"
    host.parent.mkdir(parents=True)
    host.write_bytes(b"MZ")
    monkeypatch.setattr(rd, "_wait_health", lambda *a, **k: None)
    monkeypatch.setattr(rd, "_find_window_host", lambda: host)
    monkeypatch.setattr(rd, "_run_window_process", lambda *a, **k: 3)
    try:
        rd._open_window("http://127.0.0.1:1/", tmp_path, object(), 1)
    except RuntimeError as exc:
        assert "code=3" in str(exc)
    else:
        raise AssertionError("窗口异常退出必须向上报错")
