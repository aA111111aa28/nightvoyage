"""自动 D20 检定：规则、掷骰、属性后果与休整。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import world_core as wc  # noqa: E402


def _engine(tmp_path: Path, world_id: str = "ashen") -> wc.WorldEngine:
    return wc.WorldEngine(world_id, data_dir=tmp_path)


class FixedRng:
    def __init__(self, *rolls: int) -> None:
        self.rolls = list(rolls)

    def randint(self, a: int, b: int) -> int:
        assert (a, b) == (1, 20)
        return self.rolls.pop(0)


class CaptureConnector:
    available = True

    def __init__(self, reply: str = "赛拉：门外的雪还没停。") -> None:
        self.reply = reply
        self.calls: list[list[dict]] = []

    def chat(self, messages, **_kwargs):
        self.calls.append(messages)
        return self.reply


def test_detect_check_and_dc() -> None:
    assert wc.detect_check("我推门走进酒馆，问老板有没有见过灰袍人") == "声望"
    assert wc.detect_check("我拔剑砍向守卫") == "体质"
    assert wc.detect_check("我调查墙上的痕迹") == "理智"
    assert wc.detect_check("你好，今天天气不错") is None
    assert wc.check_dc("我问问路") == 10
    assert wc.check_dc("我强行闯过去") == 13
    assert wc.check_dc("这几乎是不可能的事") == 16


def test_turn_writes_dice_and_applies_failure(tmp_path: Path) -> None:
    eng = _engine(tmp_path)
    before = eng.sheet()
    out = eng.turn("我强行拔剑砍向守卫", "tavern", None, rng=FixedRng(2))
    check = out["check"]
    assert check and check["stat"] == "体质" and check["dc"] == 13
    assert check["roll"] == 2 and check["total"] == before["体质"] + 2
    assert check["ok"] is False
    assert eng.sheet()["体质"] == before["体质"] - 1
    msgs = eng.messages()
    assert msgs[0]["role"] == "user"
    dice = [m for m in msgs if m.get("role") == "dice"]
    assert dice and dice[-1]["check"]["label"] == "体质检定"
    assert any(m.get("role") == "dm" for m in msgs)


def test_nat1_and_nat20_consequences(tmp_path: Path) -> None:
    eng = _engine(tmp_path)
    before = eng.sheet()
    out = eng.turn("我强行拔剑砍向守卫", "tavern", None, rng=FixedRng(1))
    check = out["check"]
    assert check["nat1"] and not check["ok"]
    assert eng.sheet()["体质"] == before["体质"] - 1
    assert eng.sheet()["声望"] == before["声望"] - 1

    eng2 = _engine(tmp_path / "nat20")
    out2 = eng2.turn("我拔剑砍向守卫", "gate", None, rng=FixedRng(20))
    check2 = out2["check"]
    assert check2["nat20"] and check2["ok"]
    assert eng2.sheet()["体质"] == before["体质"] + 1


def test_down_and_rest(tmp_path: Path) -> None:
    eng = _engine(tmp_path)
    eng._patch_player({"sheet": {"体质": 1, "理智": 5, "声望": 5}})
    out = eng.turn("我强行拔剑砍向守卫", "tavern", None, rng=FixedRng(2))
    assert out["check"]["ok"] is False
    assert eng.sheet()["体质"] == 0
    assert eng.player_state().get("downed") is True
    msgs = eng.messages()
    assert any(m.get("role") == "system" and "你倒下了" in m.get("content", "") for m in msgs)
    sheet = eng.rest("tavern")
    assert sheet["体质"] == 3 and sheet["理智"] == 6
    assert not eng.player_state().get("downed")
    assert any(m.get("role") == "system" and "休整" in m.get("content", "") for m in eng.messages())


def test_online_prompt_contains_check_result(tmp_path: Path) -> None:
    eng = _engine(tmp_path)
    eng.toggle_plugin("voice", False)
    conn = CaptureConnector()
    out = eng.turn("我强行拔剑砍向守卫", "tavern", conn, rng=FixedRng(2))
    assert out["check"] and out["check"]["ok"] is False
    assert conn.calls
    last = conn.calls[-1][-1]["content"]
    assert "【本回合检定结果" in last and "d20=2" in last and "失败" in last
    prompt = eng.system_prompt("tavern")
    assert "自动掷骰" in prompt and "不得改写" in prompt
