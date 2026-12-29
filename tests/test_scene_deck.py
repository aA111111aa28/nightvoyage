"""对话场景四栏书页：骰子、日志、5 个选项（仅有 Key）等纯逻辑。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import app_world as aw  # noqa: E402


class FakeEngine:
    def __init__(self, messages, meta=None, tick=1):
        self._msgs = messages
        self.meta = meta or {"id": "w-test", "name": "测试世界", "locations": [
            {"id": "l1", "name": "旧码头", "desc": "木桩"}, {"id": "l2", "name": "灯塔"}]}
        self.world = type("W", (), {"tick": tick})()

    def messages(self):
        return self._msgs

    def locations(self):
        return [{"id": "l1", "name": "旧码头"}, {"id": "l2", "name": "灯塔"}]

    def scripts(self):
        return []

    def npcs(self):
        return []

    def map_data(self):
        return {"discovered": []}


def test_combat_mode_switches_with_recent_actions():
    calm = FakeEngine([{"role": "user", "content": "我看看四周"}, {"role": "dm", "content": "风很平"}])
    assert aw._scene_in_combat(calm, "l1") is False
    fight = FakeEngine([{"role": "user", "content": "我拔剑砍向守卫"}, {"role": "dm", "content": "刀光一闪"}])
    assert aw._scene_in_combat(fight, "l1") is True


def test_log_html_filters_combat_and_daily():
    msgs = [
        {"role": "user", "content": "我问问守夜人", "loc": "l1"},
        {"role": "dm", "content": "守夜人抬起头。", "loc": "l1"},
        {"role": "user", "content": "我拔剑攻击守卫", "loc": "l1"},
        {"role": "dm", "content": "刀光一闪，守卫受伤。", "loc": "l1"},
        {"role": "system", "content": "前往灯塔（1/2）", "loc": "l1"},
    ]
    daily = aw._scene_log_html(FakeEngine(msgs[:2]), {"name": "旅人"}, "l1")
    assert "守夜人抬起头" in daily and "我问问守夜人" in daily
    # 最近 3 条含攻击 → 战斗日志；日常对话旁白被过滤，战斗旁白保留
    combat = aw._scene_log_html(FakeEngine(msgs), {"name": "旅人"}, "l1")
    assert "刀光一闪" in combat and "我拔剑攻击守卫" in combat
    assert "守夜人抬起头" not in combat


def test_fallback_options_five_and_unique():
    e = FakeEngine([])
    opts = aw._scene_fallback_options(e, "l1", limit=5)
    assert len(opts) == 5 and len(set(opts)) == 5
    assert opts[0] == "先看四周，再决定碰什么"


def test_ai_options_only_with_connector():
    e = FakeEngine([])
    assert aw._scene_ai_options(e, None, "l1", "") == []

    class Conn:
        def chat(self, *a, **k):
            return "1. 推开右边的门\n2. 问守夜人灯的事\n3. 检查水痕\n4. 沿着栈桥走\n5. 拔剑警戒"

    opts = aw._scene_ai_options(e, Conn(), "l1", "")
    assert len(opts) == 5 and opts[0] == "推开右边的门"
    assert all(x and len(x) <= 60 for x in opts)


def test_opts_key_changes_with_tick_and_loc():
    k1 = aw._opts_key("c1", "l1", 1)
    assert k1 == aw._opts_key("c1", "l1", 1)
    assert k1 != aw._opts_key("c1", "l1", 2)
    assert k1 != aw._opts_key("c1", "l2", 1)


def test_dice_html_has_animation_and_value():
    check = {"label": "理智检定", "roll": 13, "mod": 8, "total": 21, "dc": 10, "ok": True,
             "rolls": [13], "mode": "normal"}
    html = aw._dice_roll_html({"mode": "check", "check": check, "seq": 1, "text": "我看看"})
    assert "nv-roll" in html and "spin" in html and "= 21" in html and "成功" in html
    manual = aw._dice_roll_html({"mode": "manual", "value": 7, "seq": 2})
    assert "命运骰" in manual and ">7<" in manual and "不改变属性与判定" in manual
    idle = aw._dice_roll_html({"mode": "idle", "seq": 0, "note": ""})
    assert "—" in idle
