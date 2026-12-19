"""Streamlit 前端冒烟测试：用官方 AppTest 无头跑一遍 app.py。

未安装 streamlit 的环境（如 Python 3.14 的最小 venv）自动跳过，不阻断引擎测试。
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

st = pytest.importorskip("streamlit", reason="未安装 streamlit，跳过 Web 冒烟")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = Path(__file__).resolve().parents[1] / "app.py"
SAVE_DIR_NAME = "默认战役"  # 与 game_loop.DEFAULT_SAVE 一致；子路径由 save_dir 归一


def _run_app() -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    return at


def test_app_boots_without_exception(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # 让 data/ 落到临时目录，不污染仓库
    at = _run_app()
    assert not at.exception, at.exception
    assert at.title[0].value.startswith("🧠")
    # 侧栏三个分区 + 聊天输入框都在
    assert any("记忆引擎" in t.value for t in at.sidebar.title)
    assert len(at.chat_input) == 1


def test_app_handles_a_round_offline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    at = _run_app()
    at.chat_input[0].set_value("我推开门，走向吧台").run()
    assert not at.exception, at.exception
    transcript = "\n".join(m.value for m in at.markdown)
    assert "新事件" in transcript or "离线" in transcript, transcript[:400]
    events = tmp_path / "data" / "saves" / SAVE_DIR_NAME / "events.jsonl"
    assert events.exists(), "回合事件应写入 data/saves/<战役>/events.jsonl 真源"
    assert (events.parent / "world.db").exists(), "SQLite 派生索引也应落盘"


def test_first_run_wizard_lists_five_checks(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # 全新目录 = 第一次打开，没有任何战役存档
    at = _run_app()
    assert not at.exception, at.exception
    labels = [c.label for c in at.checkbox]
    wizard_items = [x for x in labels if x.startswith(('左侧「API Key」', '发一句话后', '回复是逐字'))]
    assert len(wizard_items) >= 3, labels
    assert any("sk-" in x for x in labels), "向导必须提到 sk- 前缀"
    assert any("进入酒馆" == b.label for b in at.button), [b.label for b in at.button]


def test_wizard_dismiss_sets_flag(tmp_path, monkeypatch):
    # 注意：AppTest 对 st.dialog 的元素树有已知限制（弹窗关闭后旧元素仍留在树里、
    # 其 widget key 已失效，再 run 会 KeyError）。所以这里只断言「这一次点击不报错且置位」，
    # 「不会再来打扰」由下一个用例（已有存档时不渲染向导）从另一条路径验证。
    monkeypatch.chdir(tmp_path)
    at = _run_app()
    enter = [b for b in at.button if b.label == "进入酒馆"][0]
    enter.click().run()
    assert not at.exception, at.exception
    assert at.session_state.filtered_state.get("wizard_done") is True


def test_wizard_skipped_when_archive_exists(tmp_path, monkeypatch):
    """老用户（本地已有战役）不该再看到首启向导。"""
    import game_loop

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(game_loop, "list_saves", lambda data_dir=None: [game_loop.DEFAULT_SAVE])
    monkeypatch.setattr(
        game_loop, "load_or_new", lambda data_dir=None, save_name=None: (game_loop.new_world(), False)
    )
    at = _run_app()
    assert not at.exception, at.exception
    labels = [c.label for c in at.checkbox]
    assert not any(x.startswith("发一句话后") for x in labels), labels
    assert not any(b.label in ("进入酒馆", "我去填 Key") for b in at.button)


def test_rebuild_button_requires_confirmation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    at = _run_app()
    rebuild = [b for b in at.button if b.label == "从 JSONL 重建本战役"][0]
    assert getattr(rebuild, "disabled", None) is True, "未勾确认前重建按钮必须禁用"
    confirm = [c for c in at.checkbox if c.label.startswith("我确认")][0]
    confirm.check().run()
    rebuild = [b for b in at.button if b.label == "从 JSONL 重建本战役"][0]
    assert getattr(rebuild, "disabled", None) is False, "勾选确认后按钮应可用"


def test_app_survives_broken_archive(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    target = tmp_path / "data" / "saves" / SAVE_DIR_NAME
    target.mkdir(parents=True)
    (target / "world.db").write_bytes(b"broken")
    at = _run_app()
    assert not at.exception, at.exception
    assert len(at.chat_input) == 1, "存档损坏也要能进入新场景"
