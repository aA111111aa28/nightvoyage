"""Web 版业务闭环测试：场景、回合、抽取容错、存档隔离、流式、DOT 导出。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "src"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import game_loop as gl  # noqa: E402
from llm_connector import OfflineConnector, extract_json_block, make_connector  # noqa: E402

DEFAULT_DIR = gl.save_dir(save_name=gl.DEFAULT_SAVE)


def test_new_world_scene_shape():
    world = gl.new_world()
    assert {s.id for s in world.spaces.all()} == {
        "town",
        "tavern",
        "barzone",
        "backroom",
        "attic",
    }
    assert len(world.entities) == 4
    player = world.entities.get(gl.PLAYER_ID)
    assert player.space_id == "tavern"
    assert player.attributes["backpack"] == ["火把", "5 枚铜币", "妹妹的信"]
    assert len(world.memory) == 3
    assert len(world.events) == 1
    weights = world.graph.get("player", "bartender", "familiarity")
    assert weights.ab == 2.0 and weights.ba == 1.0, "开场关系的双权重应可分别读取"


def test_offline_round_trip_keeps_engine_consistent():
    world = gl.new_world()
    connector = OfflineConnector()
    before_events = len(world.events)
    result = gl.process_turn(connector, world, "我推开门，走向吧台", persist=False)
    assert "离线演示" in result["narrative"]
    assert result["error"] == ""
    assert len(world.events) > before_events
    assert result["applied"]["events"], "每回合至少要落一条事件"
    assert world.entities.get(gl.PLAYER_ID).space_id == "barzone"


def test_process_turn_persists_and_reloads(tmp_path):
    world = gl.new_world()
    gl.process_turn(OfflineConnector(), world, "我朝老板点点头", data_dir=tmp_path, persist=True)
    db = tmp_path / "saves" / gl.safe_save_name(gl.DEFAULT_SAVE) / "world.db"
    assert db.exists(), "存档应落在 data/saves/<战役>/ 下"
    assert (db.parent / "events.jsonl").exists()

    reloaded, loaded = gl.load_or_new(tmp_path)
    assert loaded is True
    assert gl.PLAYER_ID in reloaded.entities
    assert len(reloaded.events) >= len(world.events)
    assert len(reloaded.memory) >= 3


def test_saves_are_isolated(tmp_path):
    world_a = gl.new_world()
    gl.process_turn(OfflineConnector(), world_a, "我走向吧台", data_dir=tmp_path, save_name="战役A")
    world_b = gl.new_world()
    gl.process_turn(OfflineConnector(), world_b, "我砍向醉汉", data_dir=tmp_path, save_name="战役B")

    assert gl.list_saves(tmp_path) == ["战役A", "战役B"]
    reloaded_a, _ = gl.load_or_new(tmp_path, save_name="战役A")
    reloaded_b, _ = gl.load_or_new(tmp_path, save_name="战役B")
    assert len(reloaded_a.events) != len(reloaded_b.events) or reloaded_a.events.all()[-1].action_type is not None
    assert reloaded_a.entities.get(gl.PLAYER_ID).space_id == "barzone"
    assert reloaded_b.entities.get(gl.PLAYER_ID).space_id == "tavern", "B 存档不该被 A 的移动污染"


def test_safe_save_name_strips_path_separators(tmp_path):
    assert gl.safe_save_name(" 雾港/之夜 ") == "雾港_之夜"
    assert gl.safe_save_name("") == gl.DEFAULT_SAVE
    name = gl.create_save(tmp_path, "a/b")
    assert (tmp_path / "saves" / name).is_dir()


def test_load_or_new_falls_back_on_broken_archive(tmp_path):
    broken = tmp_path / "saves" / gl.safe_save_name(gl.DEFAULT_SAVE)
    broken.mkdir(parents=True)
    (broken / "world.db").write_bytes(b"not a database")
    world, loaded = gl.load_or_new(tmp_path)
    assert loaded is False
    assert gl.PLAYER_ID in world.entities


def test_apply_extraction_is_defensive():
    world = gl.new_world()
    applied = gl.apply_extraction(
        world,
        {
            "events": [
                123,
                {"action_type": "DANCE"},
                {"action_type": "ATTACK", "target_id": "ghost", "changes": "oops", "relations": "oops"},
            ],
            "memories": [{"summary": ""}, "not a dict"],
        },
    )
    assert applied["events"], "合法的 ATTACK 仍应写入"
    assert any("未知动作类型" in s for s in applied["skipped"])
    assert any("非字典事件" in s for s in applied["skipped"])
    assert world.entities.get(gl.PLAYER_ID).state["hp"] == 100


def test_apply_extraction_move_respects_unknown_space():
    world = gl.new_world()
    gl.apply_extraction(world, {"events": [{"action_type": "MOVE", "move_to": "不存在的地方"}]})
    assert world.entities.get(gl.PLAYER_ID).space_id == gl.DEFAULT_SPACE


def test_apply_extraction_move_to_attic():
    world = gl.new_world()
    gl.apply_extraction(world, {"events": [{"action_type": "MOVE", "move_to": "attic"}]})
    player = world.entities.get(gl.PLAYER_ID)
    assert player.space_id == "attic"
    world_z = world.spaces.world_point("attic", player.local_transform.origin).z
    assert world_z >= 3.0


def test_offline_stream_narrative_yields_chunks():
    connector = OfflineConnector()
    chunks = list(connector.stream_narrative("我推开门", "上下文"))
    assert len(chunks) > 1, "流式应分块产出"
    assert "离线演示" in "".join(chunks)


def test_export_graphviz_contains_relations():
    world = gl.new_world()
    dot = gl.export_graphviz(world)
    assert dot.startswith("digraph")
    assert '"bartender"' in dot
    assert "familiarity" in dot
    # 边按 (min_id, max_id) 归一，bartender->player 方向：ab=1.0 ba=2.0
    assert "ab=1.0 ba=2.0" in dot


def test_views_and_renderers_are_safe_when_empty():
    world = gl.new_world()
    assert gl.format_context([]) == "- （暂无相关记忆，按常理推进）"
    assert gl.memory_lines([]) == ["_（本回合没有命中记忆）_"]
    view = gl.player_view(world)
    assert view["place"].startswith("tavern")
    assert view["coords"].startswith("(")
    assert view["backpack"][0] == "火把"
    stats = gl.world_view(world)
    assert stats["entities"] == 4 and stats["tick"] >= 1
    assert gl.state_to_json(world).startswith("{")


def test_memory_lines_render_retrieved_rows():
    world = gl.new_world()
    rows = gl.retrieve_context(world)
    lines = gl.memory_lines(rows)
    assert lines and lines[0].startswith("- "), "记忆树应能渲染命中结果"
    assert "权重" in lines[0]


def test_make_connector_degrades_to_offline():
    offline = make_connector("", "", "")
    assert offline.available is True
    online = make_connector("sk-test", "https://api.deepseek.com/v1", "deepseek-chat")
    assert online.available is True and online.model == "deepseek-chat"


def test_extract_json_block_handles_noise():
    text = '好的，结果如下：\n```json\n{"events": [{"action_type": "TALK"}], "memories": []}\n```\n以上。'
    data = extract_json_block(text)
    assert data["events"][0]["action_type"] == "TALK"

def test_rebuild_from_jsonl_restores_state(tmp_path):
    """删掉 SQLite 后，从两本 JSONL 全量重放应还原事件、位置、权重与记忆。"""
    world = gl.new_world()
    gl.process_turn(OfflineConnector(), world, "我走向吧台", data_dir=tmp_path)
    events_before = len(world.events)
    memories_before = len(world.memory)
    db, _ = gl.paths(tmp_path)
    db.unlink()  # 模拟索引损坏/丢失
    stats = gl.rebuild_from_jsonl(tmp_path)
    assert stats.get("ok") is True, stats
    assert stats["events"] >= events_before - 1  # 允许因坏记录少一条
    restored, loaded = gl.load_or_new(tmp_path)
    assert loaded is True
    assert len(restored.events) == stats["events"]
    assert restored.entities.get(gl.PLAYER_ID).space_id == "barzone", "移动事件应被重放"
    assert len(restored.memory) >= memories_before
    weights = restored.graph.get("bartender", "player", "familiarity")
    assert weights.ab > 0 and weights.ba > 0, "关系权重应由事件重放得到"


def test_load_or_new_self_heals_without_db(tmp_path):
    """world.db 整个不见时，load_or_new 应自动从 JSONL 重建而不是新开局。"""
    world = gl.new_world()
    gl.process_turn(OfflineConnector(), world, "我走向吧台", data_dir=tmp_path)
    gl.paths(tmp_path)[0].unlink()
    healed, loaded = gl.load_or_new(tmp_path)
    assert loaded is True, "事件流水还在，就不该丢掉进度"
    assert healed.entities.get(gl.PLAYER_ID).space_id == "barzone"


def test_rebuild_without_events_reports_error(tmp_path):
    stats = gl.rebuild_from_jsonl(tmp_path)
    assert stats.get("ok") is None
    assert "events.jsonl" in str(stats.get("error"))
