"""派生索引：可重建、可增量，按 (subject, kind) 复合键加速不对称关系检索。"""
import pytest

from spatial_memory import ActionType, EntityType, World
from spatial_memory.index import DerivedIndex


def _world() -> World:
    w = World()
    w.add_space("town", z_interval=[0, 6])
    w.add_space("inn", parent_id="town", z_interval=[0, 3])
    w.add_space("cellar", parent_id="inn", z_interval=[-3, 0])
    w.spawn("hero", EntityType.CHARACTER, "inn", visibility=True)
    w.spawn("baker", EntityType.CHARACTER, "town", visibility=True)
    w.spawn("rat", EntityType.ITEM, "cellar")
    talk = w.perform(ActionType.TALK, "hero", target_id="baker",
                     relations={"trust": {"ab": 9, "ba": 1}}, tick=1)
    w.perform(ActionType.ATTACK, "hero", target_id="rat", relations={"trust": {"ab": 2}}, tick=2)
    w.remember("m1", owner_id="baker", subject_id="hero", space_id="town",
               event_id=talk.event_id, summary="hero 来买面包")
    return w


def test_subtree_entities_and_event_lookup():
    w = _world()
    idx = DerivedIndex(w.spaces, w.entities, w.events, w.graph, w.memory).rebuild()
    assert set(idx.entities_in_subtree("town")) == {"hero", "baker", "rat"}
    assert set(idx.entities_in_subtree("inn")) == {"hero", "rat"}
    assert len(idx.events_of("hero")) == 2
    assert len(idx.events_of("rat")) == 1
    assert idx.memories_of_event(w.events.all()[0].event_id) == ["m1"]
    assert idx.stats()["weight_rows"] == 4


def test_composite_weight_index_is_asymmetric():
    w = _world()
    idx = DerivedIndex(w.spaces, w.entities, w.events, w.graph, w.memory).rebuild()
    hero_view = idx.top_relations("hero", "trust")
    baker_row = next(r for r in hero_view if r["other"] == "baker")
    assert baker_row["out"] == pytest.approx(9)
    assert baker_row["in"] == pytest.approx(1)
    baker_view = idx.top_relations("baker", "trust")
    assert next(r for r in baker_view if r["other"] == "hero")["out"] == pytest.approx(1)
    # 阈值直接走索引，不用扫全图
    assert [r["other"] for r in idx.top_relations("hero", "trust", min_weight=5)] == ["baker"]
