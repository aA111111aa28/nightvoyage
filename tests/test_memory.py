import pytest

from spatial_memory.entities import EntityType
from spatial_memory.events import ActionType
from spatial_memory.world import World


def _world() -> World:
    world = World()
    world.add_space("hall", z_interval=[0, 3])
    world.add_space("vault", z_interval=[0, 3])
    world.spawn("A", EntityType.CHARACTER, "hall", visibility=True)
    world.spawn("B", EntityType.CHARACTER, "hall", visibility=True)
    return world


def test_retrieval_prunes_outside_space_subtree():
    world = _world()
    e_hall = world.perform(ActionType.TALK, "A", target_id="B", tick=1)
    e_vault = world.perform(ActionType.INTERACT, "A", target_id="B", tick=2)
    world.remember("m-hall", owner_id="B", space_id="hall", event_id=e_hall.event_id,
                   summary="在大厅交谈")
    world.remember("m-vault", owner_id="B", space_id="vault", event_id=e_vault.event_id,
                   summary="在宝库操作")
    ids = [row["memory"].id for row in world.retrieve("A", space_id="hall")]
    assert "m-hall" in ids
    assert "m-vault" not in ids


def test_causal_expansion_pulls_in_out_of_subtree_memory():
    world = _world()
    cause = world.perform(ActionType.INTERACT, "A", target_id="B", tick=1)
    effect = world.perform(ActionType.TALK, "A", target_id="B", tick=2,
                           cause_ids=[cause.event_id])
    world.remember("m-effect", owner_id="B", space_id="hall", event_id=effect.event_id,
                   summary="交谈（果）")
    world.remember("m-cause", owner_id="B", space_id="vault", event_id=cause.event_id,
                   summary="宝库操作（因）")
    rows = {row["memory"].id: row for row in world.retrieve("A", space_id="hall")}
    assert "m-cause" in rows
    assert rows["m-cause"]["cause_depth"] == 1


def test_causal_depth_reduces_score():
    world = _world()
    e1 = world.perform(ActionType.TALK, "A", target_id="B", tick=1)
    world.remember("near", owner_id="B", space_id="hall", event_id=e1.event_id,
                   summary="直接经历", importance=1.0)
    far = world.remember("far", owner_id="B", space_id="hall", event_id=e1.event_id,
                         summary="隔了一层", importance=1.0)
    world.memory.add(far.model_copy(update={"cause_depth": 2}))
    scores = {row["memory"].id: row["score"] for row in world.retrieve("A", space_id="hall")}
    assert scores["near"] > scores["far"]


def test_recency_decays_with_tick_but_node_is_kept():
    world = _world()
    e1 = world.perform(ActionType.TALK, "A", target_id="B", tick=1)
    world.remember("old", owner_id="B", space_id="hall", event_id=e1.event_id)
    fresh = world.retrieve("A", space_id="hall")[0]["score"]
    world.tick = 300
    aged = world.retrieve("A", space_id="hall")[0]["score"]
    assert fresh > aged
    assert len(world.memory) == 1  # 衰减不删记忆


def test_tombstone_is_excluded_but_retained():
    world = _world()
    e1 = world.perform(ActionType.TALK, "A", target_id="B", tick=1)
    world.remember("m1", owner_id="B", space_id="hall", event_id=e1.event_id)
    world.memory.tombstone("m1")
    assert world.retrieve("A", space_id="hall") == []
    assert len(world.memory) == 1
