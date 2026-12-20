"""离线旁白回声（P3）：没有 API Key 时，驻场 DM 也要接住玩家说的话。

本模块不走 conftest 的样例内容（产品出厂是空书架），每个用例自己通过
community.publish + register 在 tmp_path 里造一本世界书，用完删除。
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import community as cm
import world_core as wc


def _world_payload(desc: str = "木桩上挂着一排生锈的灯。"):
    loc = {"id": "l1", "name": "旧码头", "desc": desc,
           "hook": "守夜人说，昨晚有人从水里爬上来。"}
    return {
        "name": "雾港纪事", "subtitle": "潮水带回来的东西", "era": "蒸汽历 88 年",
        "blurb": "雾港的灯灭了一夜，第二天沙滩上多了脚印。", "tags": ["航海", "悬疑"],
        "worldbook": {"lore": ["灯塔第一次没有亮。"], "history": [],
                      "factions": [], "locations": [loc], "rules": [], "rumors": []},
        "locations": [loc],
        "npcs": [{"id": "n1", "name": "赛拉", "role": "守夜人副官",
                  "persona": "说话短，先问风险。", "accent": "#8fb7ff"}],
        "companions": [],
    }


@contextmanager
def _world(tmp_path: Path, desc: str = "木桩上挂着一排生锈的灯。"):
    item = cm.publish("worldbook", "雾港纪事", "测试作者", _world_payload(desc), root=tmp_path)
    eng = None
    try:
        cm.register(root=tmp_path)
        eng = wc.WorldEngine(item["id"], data_dir=tmp_path / "worlds")
        yield item["id"], eng
    finally:
        if eng is not None:
            eng.close()
        cm.delete(item["id"], root=tmp_path)
        assert item["id"] not in wc.WORLD_INDEX


class FixedRng:
    def __init__(self, *rolls: int) -> None:
        self.rolls = list(rolls)

    def randint(self, a: int, b: int) -> int:
        assert (a, b) == (1, 20)
        return self.rolls.pop(0)


def test_first_turn_echoes_what_player_did(tmp_path: Path) -> None:
    with _world(tmp_path) as (_, eng):
        text = "我去码头找老张"
        reply = eng.turn(text, "l1", None)["reply"]
        assert "码头" in reply
        assert "老张" in reply
        assert text not in reply
        assert len(reply) <= 240
        assert "\n" in reply


def test_two_turns_vary(tmp_path: Path) -> None:
    with _world(tmp_path) as (_, eng):
        text = "我去码头找老张"
        first = eng.turn(text, "l1", None)["reply"]
        second = eng.turn(text, "l1", None)["reply"]
        assert first != second
        for reply in (first, second):
            assert "码头" in reply and "老张" in reply
            assert len(reply) <= 240
            assert "\n" in reply


def test_nat20_and_nat1_semantics_preserved(tmp_path: Path) -> None:
    with _world(tmp_path) as (_, eng):
        out = eng.turn("我拔剑砍向守卫", "l1", None, rng=FixedRng(20))
        check = out["check"]
        assert check and check["nat20"] and check["ok"]
        assert "20" in out["reply"] and "顺" in out["reply"]

        out = eng.turn("我拔剑砍向守卫", "l1", None, rng=FixedRng(1))
        check = out["check"]
        assert check and check["nat1"] and not check["ok"]
        assert "你把柄落在了别人眼里" in out["reply"]
        assert "守卫" in out["reply"]


def test_npc_fallback_line_has_content(tmp_path: Path) -> None:
    with _world(tmp_path) as (_, eng):
        reply = eng.turn("我去码头找老张", "l1", None)["reply"]
        lines = [x for x in reply.split("\n") if x.startswith("赛拉：")]
        assert lines, reply
        body = lines[0][len("赛拉："):]
        assert body and body != "……"
        assert ("老张" in body) or ("码头" in body)


def test_long_location_desc_keeps_limit(tmp_path: Path) -> None:
    desc = "雾从水面爬上来，" + "灯柱一根根歪着，" * 40
    with _world(tmp_path, desc=desc) as (_, eng):
        reply = eng.turn("我去码头找老张", "l1", None)["reply"]
        assert len(reply) <= 240
        assert "\n" in reply
        assert "码头" in reply and "老张" in reply


def test_handwritten_npc_lines_take_priority(tmp_path: Path, monkeypatch) -> None:
    line = "赛拉：别碰那封信，它还没烧完。"
    monkeypatch.setitem(wc.OFFLINE_NPC_LINES, "n1", [line])
    with _world(tmp_path) as (_, eng):
        reply = eng.turn("我去码头找老张", "l1", None)["reply"]
        assert line in reply


def test_no_check_reaction_still_echoes(tmp_path: Path) -> None:
    with _world(tmp_path) as (_, eng):
        out = eng.turn("我走向长街", "l1", None)
        assert not out.get("check")
        reply = out["reply"]
        assert "长街" in reply
        assert ("路只剩一条" in reply) or ("你往前走了几步" in reply)
        assert len(reply) <= 240


def test_pov_first_adapts_pronouns(tmp_path: Path) -> None:
    with _world(tmp_path) as (wid, _eng):
        wc.WORLD_INDEX[wid]["pov"] = "first"
        eng2 = None
        try:
            eng2 = wc.WorldEngine(wid, data_dir=tmp_path / "worlds-pov")
            reply = eng2.turn("我去码头找老张", "l1", None)["reply"]
        finally:
            if eng2 is not None:
                eng2.close()
            wc.WORLD_INDEX[wid].pop("pov", None)
        lines = reply.split("\n")
        assert len(lines) >= 2
        assert "我往码头去" in lines[1] or "我朝码头过去" in lines[1]
        assert "你往码头去" not in lines[1]


def test_unrelated_small_talk_does_not_crash(tmp_path: Path) -> None:
    with _world(tmp_path) as (_, eng):
        out = eng.turn("你好，今天天气不错", "l1", None)
        assert not out.get("check")
        reply = out["reply"]
        assert reply and len(reply) <= 240
        assert "\n" in reply
