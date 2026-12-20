"""本机设置（记住 Key）的单元测试：只用临时 DND_HOME，绝不碰真实用户目录。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import local_settings as ls  # noqa: E402


def test_save_and_read_back(tmp_path, monkeypatch):
    monkeypatch.setenv("DND_HOME", str(tmp_path))
    monkeypatch.delenv("DND_API_KEY", raising=False)
    assert ls.get_api_key() == ""
    assert ls.set_api_key("sk-test-1234567890") is True
    assert ls.get_api_key() == "sk-test-1234567890"
    assert ls.settings_path() == tmp_path / "settings.json"


def test_clear_removes_copy(tmp_path, monkeypatch):
    monkeypatch.setenv("DND_HOME", str(tmp_path))
    monkeypatch.delenv("DND_API_KEY", raising=False)
    ls.set_api_key("sk-abc")
    ls.clear_api_key()
    assert ls.get_api_key() == ""
    data = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert "api_key" not in data


def test_env_var_wins_over_saved(tmp_path, monkeypatch):
    monkeypatch.setenv("DND_HOME", str(tmp_path))
    ls.set_api_key("sk-saved")
    monkeypatch.setenv("DND_API_KEY", "sk-from-env")
    assert ls.get_api_key() == "sk-from-env"


def test_corrupt_file_degrades_to_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("DND_HOME", str(tmp_path))
    monkeypatch.delenv("DND_API_KEY", raising=False)
    (tmp_path / "settings.json").write_text("{not json", encoding="utf-8")
    assert ls.load() == {}
    assert ls.get_api_key() == ""
    assert ls.set_api_key("sk-new") is True
    assert ls.get_api_key() == "sk-new"


def test_ui_prefs_whitelist_and_persist(tmp_path, monkeypatch):
    monkeypatch.setenv("DND_HOME", str(tmp_path))
    assert ls.get_ui("ui_theme", "cream") == "cream"
    assert ls.set_ui("ui_theme", "contrast") is True
    assert ls.get_ui("ui_theme", "cream") == "contrast"
    assert ls.set_ui("ui_font", "huge") is False
    assert ls.get_ui("ui_font", "normal") == "normal"
    assert ls.set_ui("unknown", "x") is False


def test_mask_hides_middle():
    assert ls.mask("") == ""
    assert ls.mask("short") == "*****"
    masked = ls.mask("sk-1234567890abcdef")
    assert masked.startswith("sk-123")
    assert masked.endswith("cdef")
    assert "4567890ab" not in masked


def test_write_failure_is_swallowed(tmp_path, monkeypatch):
    blocker = tmp_path / "blocked"
    blocker.write_text("i am a file", encoding="utf-8")
    monkeypatch.setenv("DND_HOME", str(blocker))
    assert ls.set_api_key("sk-x") is False
