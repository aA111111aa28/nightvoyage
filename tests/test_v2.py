"""v2.0：DLC 世界书、剧本、对话存档、多层地图与时间插件。"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import conversations as cv  # noqa: E402
import script_store as sm  # noqa: E402
import world_core as wc  # noqa: E402
import world_map as wm  # noqa: E402


def _meta(wid: str, name: str, loc_names: list[str], **extra):
    locs = [{"id": "loc-" + str(i + 1), "name": n, "desc": n + "的描述", "hook": ""}
            for i, n in enumerate(loc_names)]
    out = {"id": wid, "name": name, "background": name + "的背景",
           "locations": copy.deepcopy(locs), "npcs": [], "companions": [],
           "worldbook": {"locations": copy.deepcopy(locs), "rules": [], "lore": [], "rumors": []},
           "rules": [], "lore": [], "map": {"mode": "vector", "layers": []}}
    out.update(extra)
    return out


def test_multilayer_map_has_nodes_edges_and_path() -> None:
    meta = _meta("w-map", "绘图世界", ["旧码头", "灯塔广场", "断桥"])
    layers = wm.infer_layers(meta)
    assert len(layers) >= 4
    assert {x["kind"] for x in layers[:4]} >= {"terrain", "climate", "region", "route"}
    graph = wm.travel_graph(meta)
    assert graph["nodes"]
    path = wm.path_between(meta, "loc-1", "loc-2")
    assert path is not None and len(path) >= 1
    seed = wm.reveal_seed(meta, "loc-1")
    node_ids = {x["id"] for layer in layers for x in layer.get("nodes") or []}
    assert seed and set(seed) <= node_ids
    route = next((x for x in layers if x["kind"] == "route"), layers[-1])
    loc_nodes = set(wm.location_node_ids(route).values())
    assert loc_nodes & set(seed)
    assert wm.find_location_by_name(meta, "去灯塔广场") == "loc-2"


def test_dlc_worldbook_is_incremental_and_main_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    main = _meta("w-main", "主世界", ["旧码头", "灯塔广场"])
    dlc = _meta("w-dlc", "北岸补丁", ["旧码头", "灰烬别院"], dlc_parent="w-main")
    dlc["worldbook"]["lore"] = ["北岸的潮声里有人在数灯。"]
    worlds = [main, dlc]
    monkeypatch.setattr(wc, "WORLDS", worlds)
    monkeypatch.setitem(wc.WORLD_INDEX, "w-main", main)
    monkeypatch.setitem(wc.WORLD_INDEX, "w-dlc", dlc)
    merged = cv.compose_world_meta("w-main", ["w-dlc"])
    names = [x["name"] for x in merged["locations"]]
    assert names.count("旧码头") == 1
    assert "灰烬别院" in names
    assert merged["dlc_names"] == ["北岸补丁"]
    assert "北岸的潮声里有人在数灯。" in merged["worldbook"]["lore"]
    assert cv.dlc_worlds_for("w-main") == [dlc]


def test_script_store_crud_and_permissions(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    main = _meta("w-script", "剧本世界", ["旧码头"])
    monkeypatch.setitem(wc.WORLD_INDEX, "w-script", main)
    with pytest.raises(ValueError):
        sm.add_script("不存在", {"title": "无主", "scenes": ["一"]}, root=tmp_path)
    row = sm.add_script(
        "w-script",
        {"title": "雾中的灯", "pitch": "守夜人丢了灯。", "scenes": ["第一幕 码头", "第二幕 灯塔"],
         "hooks": ["灯灭了"], "permissions": {"pov_switch": False, "custom_opening": False}},
        author="旅人", root=tmp_path,
    )
    assert row["world"] == "w-script"
    assert row["permissions"]["pov_switch"] is False
    assert row["permissions"]["dlc_scripts"] is True
    got = sm.scripts_for("w-script", root=tmp_path)
    assert any(x["id"] == row["id"] for x in got)
    updated = sm.update_script(row["id"], {"title": "雾中的灯（改）"}, root=tmp_path)
    assert updated is not None and updated["title"] == "雾中的灯（改）"
    assert sm.delete_script(row["id"], root=tmp_path) is True
    assert all(x["id"] != row["id"] for x in sm.scripts_for("w-script", root=tmp_path))


def test_conversations_are_isolated_and_auto_numbered(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    main = _meta("w-conv", "对话世界", ["旧码头", "灯塔广场"])
    monkeypatch.setitem(wc.WORLD_INDEX, "w-conv", main)
    monkeypatch.setattr(wc, "WORLDS", [main])
    one = cv.create_conversation("w-conv", title="", root=tmp_path)
    two = cv.create_conversation("w-conv", title="", root=tmp_path)
    assert one["title"] == "对话世界 001"
    assert two["title"] == "对话世界 002"
    assert one["id"] != two["id"]
    e1 = cv.engine_for(one["id"], root=tmp_path)
    e2 = cv.engine_for(two["id"], root=tmp_path)
    res = e1.turn("我先看看四周。", one["loc_id"])
    assert res.get("reply")
    assert any(m.get("role") == "user" for m in cv.engine_for(one["id"], root=tmp_path).messages())
    assert not any(m.get("role") == "user" for m in e2.messages())
    rows = cv.list_conversations(tmp_path)
    assert len(rows) == 2
    assert cv.delete_conversation(one["id"], tmp_path) is True
    assert len(cv.list_conversations(tmp_path)) == 1


def test_time_plugin_and_round_advance(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    main = _meta("w-time", "时间世界", ["旧码头"], plugins=dict(wc.DEFAULT_PLUGINS) if hasattr(wc, "DEFAULT_PLUGINS") else {})
    monkeypatch.setitem(wc.WORLD_INDEX, "w-time", main)
    eng = wc.WorldEngine("w-time", meta=copy.deepcopy(main), data_path=tmp_path / "eng")
    plugins = {x["id"]: x["enabled"] for x in eng.plugins()}
    assert len(plugins) == 8 and plugins.get("time") is True
    assert eng.time_label() == "第 1 日 · 08:00 · 初秋"
    eng.turn("我看看码头的灯。", "loc-1")
    assert eng.time_label() == "第 1 日 · 08:10 · 初秋"
    eng.toggle_plugin("time", False)
    assert eng.time_label() == ""

def test_unrevealed_place_cannot_be_fast_travelled_and_rest_needs_down(tmp_path: Path) -> None:
    main = _meta("w-guard", "防线世界", ["A港", "B镇", "C丘", "D塔", "E林", "F谷", "G桥", "H湾"])
    eng = wc.WorldEngine("w-guard", meta=copy.deepcopy(main), data_path=tmp_path / "eng")
    eng.ensure_map_for("loc-1")
    assert eng._attempt_travel("前往C丘", "loc-1") is None  # 没被探索或提及的地点不能直达
    ok = eng._attempt_travel("前往B镇", "loc-1")  # 相邻的 B 镇已被点亮，可以出发
    assert ok is not None and ok.get("dest") == "loc-2"
    before = eng.sheet()
    seen = len(eng.messages())
    eng.rest("loc-0")  # 没倒下不能休整回血，也不写事件
    assert eng.sheet() == before
    assert len(eng.messages()) == seen
