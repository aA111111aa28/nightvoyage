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


def test_initial_url_prefers_local_splash(tmp_path, monkeypatch) -> None:
    splash = tmp_path / "splash.html"
    splash.write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(rd, "_splash_path", lambda: splash)
    initial, showing = rd._initial_url("http://127.0.0.1:8603/")
    assert showing is True
    assert initial.startswith("file:///") and initial.endswith("splash.html")


def test_initial_url_falls_back_to_app_when_splash_missing(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(rd, "_splash_path", lambda: tmp_path / "missing.html")
    assert rd._initial_url("http://127.0.0.1:8603/") == ("http://127.0.0.1:8603/", False)
