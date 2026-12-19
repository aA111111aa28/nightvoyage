"""社区创作：发布、注册、删除，以及提示词型插件。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import community as cm
import world_core as wc


def _world_payload():
    loc = {"id": "l1", "name": "旧码头", "desc": "木桩上挂着一排生锈的灯。",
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


def test_publish_worldbook_registers_and_runs(tmp_path):
    item = cm.publish("worldbook", "雾港纪事", "测试作者", _world_payload(), root=tmp_path)
    try:
        cm.register(root=tmp_path)
        meta = wc.WORLD_INDEX[item["id"]]
        assert meta["custom"] is True
        assert meta["author"] == "测试作者"
        assert meta["locations"][0]["name"] == "旧码头"
        eng = wc.WorldEngine(item["id"], data_dir=tmp_path / "worlds")
        out = eng.turn("我走上码头，问守夜人昨晚看见了什么。", "l1", connector=None)
        assert out["reply"]
        eng.close()
    finally:
        cm.delete(item["id"], root=tmp_path)
    assert item["id"] not in wc.WORLD_INDEX


def test_character_rules_module_stay_in_their_plazas(tmp_path):
    char = cm.publish("character", "守灯人", "测试作者", {
        "name": "守灯人", "role": "守夜人", "world": "", "line": "灯不灭，人不散。",
        "quote": "灯不灭，人不散。", "color": "#e8c372",
        "stats": {"体质": 7, "理智": 8, "声望": 5}, "gear": ["火镰"]}, root=tmp_path)
    rule = cm.publish("ruleset", "雾港低魔", "测试作者", {
        "name": "雾港低魔", "tag": "低魔", "desc": "火器能伤到雾里的东西。",
        "bullets": ["每次开枪，记一次回声。"]}, root=tmp_path)
    mod = cm.publish("module", "第七盏灯", "测试作者", {
        "title": "第七盏灯", "world": "", "level": "1–3 级", "players": "1–4 人",
        "length": "2 次聚会", "pitch": "灯油只剩最后一夜。",
        "scenes": ["旧码头：先过守夜人"], "hooks": ["守夜人请你查失踪"],
        "reward": "一盏不灭的灯。"}, root=tmp_path)
    try:
        cm.register(root=tmp_path)
        assert any(c["id"] == char["id"] for c in wc.CHARACTERS)
        assert any(r["id"] == rule["id"] for r in wc.RULESETS)
        assert any(m["id"] == mod["id"] for m in wc.MODULES)
        assert next(m for m in wc.MODULES if m["id"] == mod["id"])["world"] in wc.WORLD_INDEX
    finally:
        for item in (char, rule, mod):
            cm.delete(item["id"], root=tmp_path)
    assert not any(c["id"] == char["id"] for c in wc.CHARACTERS)


def test_prompt_plugin_install_and_inject(tmp_path):
    eng = wc.WorldEngine("ashen", data_dir=tmp_path / "worlds")
    try:
        eng.install_plugin({"id": "u-pl-test", "name": "潮汐", "icon": "🌊",
                            "desc": "每回合先写风。", "prompt": "每回合开头先写一句潮汐与风向。"})
        rows = {p["id"]: p for p in eng.plugins()}
        assert rows["u-pl-test"]["enabled"] is True
        assert rows["u-pl-test"]["official"] is False
        text = eng.system_prompt("gate")
        assert "世界附加规则" in text
        assert "潮汐与风向" in text
        eng.uninstall_plugin("u-pl-test")
        assert "潮汐与风向" not in eng.system_prompt("gate")
    finally:
        eng.close()


def test_delete_plugin_uninstalls_from_worlds(tmp_path):
    eng = wc.WorldEngine("ashen", data_dir=tmp_path / "worlds")
    try:
        item = cm.publish("plugin", "潮汐", "测试作者", {
            "name": "潮汐", "icon": "🌊", "desc": "每回合先写风。",
            "prompt": "每回合开头先写一句潮汐与风向。"}, root=tmp_path)
        eng.install_plugin({"id": item["id"], "name": "潮汐", "icon": "🌊",
                            "desc": "每回合先写风。", "prompt": "每回合开头先写一句潮汐与风向。"})
        assert item["id"] in [p["id"] for p in eng.plugins()]
        cm.delete(item["id"], root=tmp_path)
        assert item["id"] not in [p["id"] for p in eng.plugins()]
        assert "潮汐与风向" not in eng.system_prompt("gate")
    finally:
        eng.close()


def test_community_page_has_no_grid_modulo_bug():
    src = Path(__file__).resolve().parents[1] / "app_world.py"
    text = src.read_text(encoding="utf-8")
    assert "with cols[i % len(cols)]:" in text
    assert "def page_create()" in text

def test_worldbook_payload_locations_have_ids_and_register_once(tmp_path):
    import world_audit as wa
    res = wa.audit_worldbook({
        "name": "雾港纪事",
        "background": "一座被潮汐和雾包围的自由港，船东与守夜人轮流坐庄，低魔而保守。",
        "locations": "旧码头|木桩上挂着一排生锈的灯|守夜人说昨晚有人从水里爬上来",
        "legends": "三百年前，雾港的灯塔第一次没有亮。",
    })
    data = wa.build_worldbook_payload(res["fields"], author="测试作者", review=res)
    assert len(data["locations"]) == 1
    assert data["locations"][0]["id"]
    item = cm.publish("worldbook", "雾港纪事", "测试作者", data, root=tmp_path)
    try:
        cm.register(root=tmp_path)
        meta = wc.WORLD_INDEX[item["id"]]
        assert len(meta["locations"]) == 1
        assert len(meta["worldbook"]["locations"]) == 1
    finally:
        cm.delete(item["id"], root=tmp_path)


def test_worldbook_map_text_and_image_payloads(tmp_path):
    import world_audit as wa
    base = {
        "name": "雾港地图志",
        "background": "一座被潮汐和雾包围的自由港，船东与守夜人轮流坐庄，低魔而保守。",
        "locations": "旧码头|木桩上挂着一排生锈的灯|守夜人说昨晚有人从水里爬上来",
    }
    res = wa.audit_worldbook({**base, "map": {"mode": "text", "text": "北岸山脉，南岸雾港。"}})
    assert res["fields"]["map"] == {"mode": "text", "text": "北岸山脉，南岸雾港。"}
    data = wa.build_worldbook_payload(res["fields"], author="测试作者", review=res)
    assert data["map"] == {"mode": "text", "text": "北岸山脉，南岸雾港。"}
    item = cm.publish("worldbook", "雾港地图志", "测试作者", data, root=tmp_path)
    try:
        cm.register(root=tmp_path)
        meta = wc.WORLD_INDEX[item["id"]]
        assert meta["map"]["text"] == "北岸山脉，南岸雾港。"
        eng = wc.WorldEngine(item["id"], data_dir=tmp_path / "worlds")
        try:
            md = eng.map_data()
            assert md["source"] == "text" and md["text"] == "北岸山脉，南岸雾港。"
            assert md["generated"] is False
        finally:
            eng.close()
    finally:
        cm.delete(item["id"], root=tmp_path)

    image = "data:image/png;base64," + "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
    res = wa.audit_worldbook({**base, "map": {"mode": "image", "image": image, "filename": "手绘地图.png"}})
    assert res["fields"]["map"] == {"mode": "image", "image": image, "filename": "手绘地图.png"}
    data = wa.build_worldbook_payload(res["fields"], author="测试作者", review=res)
    assert data["map"]["image"] == image

    bad = wa.audit_worldbook({**base, "map": {"mode": "image", "image": "data:image/svg+xml;base64,PHN2Zz48L3N2Zz4="}})
    assert bad["fields"]["map"] == {}
    long_text = wa.normalize_map({"mode": "text", "text": "雾" * 2000})
    assert len(long_text["text"]) == wa.MAX_MAP_TEXT


def test_legacy_world_without_location_ids_dedupes_on_register(tmp_path):
    loc = {"name": "旧码头", "desc": "生锈的灯", "hook": "有人从水里爬上来"}
    data = {
        "name": "旧港", "subtitle": "无编号地点", "era": "未记年",
        "blurb": "一座旧港。", "tags": [], "npcs": [], "companions": [],
        "worldbook": {"lore": ["旧港传说。"], "history": [], "factions": [],
                      "locations": [dict(loc)], "rules": [], "rumors": []},
        "locations": [dict(loc)],
    }
    item = cm.publish("worldbook", "旧港", "测试作者", data, root=tmp_path)
    try:
        cm.register(root=tmp_path)
        meta = wc.WORLD_INDEX[item["id"]]
        assert len(meta["locations"]) == 1
        assert len(meta["worldbook"]["locations"]) == 1
        assert meta["locations"][0]["id"] == "loc-1"
    finally:
        cm.delete(item["id"], root=tmp_path)


def test_empty_worldbook_placeholder_and_generated_location_turn(tmp_path, monkeypatch):
    data = {
        "name": "无地点世界", "subtitle": "先有世界，后有地名", "era": "未记年",
        "blurb": "只有背景、没有写地点。", "tags": ["实验"],
        "npcs": [], "companions": [],
        "worldbook": {"lore": ["一场大雾多年不散。"], "history": [], "factions": [],
                      "locations": [], "rules": [], "rumors": []},
        "locations": [],
    }
    item = cm.publish("worldbook", "无地点世界", "测试作者", data, root=tmp_path)
    try:
        cm.register(root=tmp_path)
        meta = wc.WORLD_INDEX[item["id"]]
        assert [x["name"] for x in meta["locations"]] == ["未名之地"]
        assert meta["locations"][0]["id"] == wc.PLACEHOLDER_LOCATION["id"]
        assert meta["locations"][0].get("placeholder")
        assert wc.locations_without_placeholder(meta) == []
        eng = wc.WorldEngine(item["id"], data_dir=tmp_path / "worlds")
        prompt = eng.system_prompt("start")
        assert "【待定地点】" in prompt and "[新地点]" in prompt
        monkeypatch.setattr(wc.humanizer, "local_clean", lambda x: x)
        monkeypatch.setattr(wc.humanizer, "humanize", lambda text, connector=None, **kw: text)
        class FakeConnector:
            available = True
            def chat(self, messages, **kwargs):
                return "雾港的灯在潮气里发白。\n[新地点] 雾港|潮水退去后的石阶|有人从水里爬上来"
        out = eng.turn("我四处看看。", "start", connector=FakeConnector())
        assert out["new_locations"] == ["雾港"]
        assert "[新地点]" not in out["reply"] and "雾港" in out["reply"]
        rows = wc.locations_without_placeholder(eng.meta)
        assert len(rows) == 1 and rows[0]["name"] == "雾港" and rows[0]["id"] == "start"
        assert all(not x.get("placeholder") for x in eng.meta["locations"])
        assert eng.meta["worldbook"]["locations"][0]["name"] == "雾港"
        assert eng.dynamic_locations_file().exists()
        assert eng.add_generated_location("雾港")["id"] == "start"
        again = wc.WorldEngine(item["id"], data_dir=tmp_path / "worlds")
        assert [x["name"] for x in wc.locations_without_placeholder(again.meta)] == ["雾港"]
        assert "【待定地点】" not in again.system_prompt("start")
    finally:
        cm.delete(item["id"], root=tmp_path)
