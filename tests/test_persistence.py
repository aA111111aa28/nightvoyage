"""持久化契约：SQLite 快照 + JSONL 事件流（只追加）。"""
import json

import pytest

from spatial_memory import ActionType, EntityType, LocalTransform, Vec3, World
from spatial_memory.persistence import JsonlEventSink, SqliteStore


def _world() -> World:
    w = World()
    w.add_space("tower", z_interval=[0, 12])
    w.add_space("L1", parent_id="tower", z_interval=[0, 3])
    w.add_space("atrium", parent_id="tower", z_interval=[0, 9])
    w.spawn("hero", EntityType.CHARACTER, "L1", state={"hp": 100, "status": "alive"})
    w.spawn("orc", EntityType.CHARACTER, "atrium", state={"hp": 50, "status": "alive"})
    mv = w.perform_move("hero", "atrium", LocalTransform(origin=Vec3(z=7.5)))
    w.perform(ActionType.ATTACK, "hero", target_id="orc",
              relations={"trust": {"ab": 4, "ba": 1}},
              changes={"orc": {"hp": 10}}, cause_ids=[mv.event_id], tick=2)
    w.remember("m1", owner_id="hero", subject_id="orc", space_id="atrium",
               event_id=mv.event_id, summary="第一次爬上中庭")
    return w


def test_sqlite_roundtrip_keeps_local_coordinates_only(tmp_path):
    w = _world()
    store = SqliteStore(tmp_path / "world.db", tmp_path / "events.jsonl")
    stats = store.save_world(w)
    assert stats["events_new"] == 2
    assert stats["jsonl_appended"] == 2

    loaded = store.load_world()
    assert loaded.spaces.get("atrium").local_transform.origin.z == 0
    assert loaded.entities.get("hero").local_transform.origin.z == pytest.approx(7.5)
    assert loaded.entities.get("orc").state["hp"] == 10
    assert loaded.graph.get("hero", "orc", "trust").ab == pytest.approx(4)
    assert loaded.memory.get("m1").summary == "第一次爬上中庭"
    assert len(loaded.events) == 2
    store.close()


def test_events_are_append_only_and_idempotent(tmp_path):
    """红线：事件表只 INSERT OR IGNORE，重复存档不会重复写入。"""
    w = _world()
    store = SqliteStore(tmp_path / "world.db", tmp_path / "events.jsonl")
    store.save_world(w)
    second = store.save_world(w)          # 再存一次
    assert second["events_new"] == 0
    assert second["jsonl_appended"] == 0
    assert store.events.count() == 2
    # 事件流里的行数 == 世界里的行数
    assert store._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 2
    store.close()


def test_jsonl_is_the_source_of_truth_for_events(tmp_path):
    db = tmp_path / "world.db"
    sink = tmp_path / "events.jsonl"
    w = _world()
    store = SqliteStore(db, sink)
    store.save_world(w)
    store.close()

    raw = [json.loads(line) for line in sink.read_text(encoding="utf-8").splitlines() if line]
    assert [r["event_id"] for r in raw] == [e.event_id for e in w.events.all()]

    # 从 JSONL 独立重建：事件流自己就能还原世界
    fresh = SqliteStore(db, sink).load_world()
    assert [e.event_id for e in fresh.events.all()] == [e.event_id for e in w.events.all()]
