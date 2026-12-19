"""架构师指定的三个黄金场景测试（人工 Review 重点）。"""
import pytest

from spatial_memory.entities import EntityType
from spatial_memory.events import ActionType
from spatial_memory.geometry import LocalTransform, Vec3
from spatial_memory.spaces import TopologyType
from spatial_memory.world import World


# ---------------------------------------------------------------- 场景 1
def _tower() -> World:
    world = World()
    world.add_space("tower", z_interval=[0, 3])
    world.add_space("L1", parent_id="tower", origin=Vec3(z=0), z_interval=[0, 3])
    world.add_space("L2", parent_id="tower", origin=Vec3(z=3), z_interval=[0, 3])
    world.add_space("L3", parent_id="tower", origin=Vec3(z=6), z_interval=[0, 3])
    world.add_space("atrium", parent_id="tower", origin=Vec3(x=8), z_interval=[0, 9],
                    topology_type=TopologyType.VOLUME)
    return world


def test_golden_1_cross_floor_navigation_z_axis():
    """三层塔楼 + 贯通 L1-L3 的中庭：从 L1 走到 L3 中庭，Z 必须由 compose 算出。"""
    world = _tower()
    world.spawn("player", EntityType.CHARACTER, "L1",
                local=LocalTransform(origin=Vec3(x=0, y=0, z=1)), visibility=True)

    # L1 地面 z=0，玩家站在 z=1
    assert world.entities.world_position("player").z == pytest.approx(1.0)

    e = world.perform_move("player", "atrium", LocalTransform(origin=Vec3(x=0, y=0, z=7.5)), )

    # 中庭是 VOLUME，世界 Z 区间横跨 0-9
    assert world.spaces.world_z_range("atrium") == pytest.approx([0.0, 9.0])
    # 玩家世界 Z = 中庭父链（tower z=0）+ 7.5
    assert world.entities.world_position("player").z == pytest.approx(7.5)
    assert e.payload["from_space"] == "L1"
    assert e.payload["to_space"] == "atrium"

    # 换一个楼层：L3 房间基面在 z=6，站在房间 z=1 处 = 世界 z=7
    world.add_space("L3-room", parent_id="L3", origin=Vec3(z=0), z_interval=[0, 3])
    assert world.spaces.world_point("L3-room", Vec3(z=1)).z == pytest.approx(7.0)

    # 整栋楼抬升 2：子树全部跟随，无需改任何实体数据
    world.spaces.move_space("tower", LocalTransform(origin=Vec3(z=2)))
    assert world.entities.world_position("player").z == pytest.approx(9.5)
    assert world.spaces.world_z_range("L3") == pytest.approx([8.0, 11.0])


# ---------------------------------------------------------------- 场景 2
def test_golden_2_asymmetric_weight_retrieval():
    """A 对 B 信任 9，B 对 A 信任 1：同一份记忆，两侧检索打分必须不对称。"""
    world = World()
    world.add_space("hall", z_interval=[0, 3])
    world.spawn("A", EntityType.CHARACTER, "hall", visibility=True)
    world.spawn("B", EntityType.CHARACTER, "hall", visibility=True)

    talk = world.perform(
        ActionType.TALK, "A", target_id="B",
        relations={"trust": {"ab": 9, "ba": 1}},
        payload={"topic": "求助：帮我打开宝库"},
        tick=1,
    )
    assert world.graph.get("A", "B", "trust").ab == pytest.approx(9)
    assert world.graph.get("B", "A", "trust").ab == pytest.approx(1)

    world.remember("m-b-help", owner_id="B", subject_id="A", space_id="hall",
                   event_id=talk.event_id, summary="A 向我求助过", importance=1.0)

    from_a = world.retrieve("A", space_id="hall")
    from_b = world.retrieve("B", space_id="hall")
    assert from_a[0]["relation_weight"] == pytest.approx(9)
    assert from_b[0]["relation_weight"] == pytest.approx(1)
    assert from_a[0]["score"] > from_b[0]["score"]

    tree_a = world.memory.context_tree(world.spaces, world.entities, world.events,
                                       world.graph, "A", world.tick, space_id="hall")
    tree_b = world.memory.context_tree(world.spaces, world.entities, world.events,
                                       world.graph, "B", world.tick, space_id="hall")
    assert tree_a["spaces"]["hall"][0]["weight"] == pytest.approx(9)
    assert tree_b["spaces"]["hall"][0]["weight"] == pytest.approx(1)


# ---------------------------------------------------------------- 场景 3
def test_golden_3_event_replay_time_travel():
    """Move → Attack → Die 三连事件：回放到 Attack 之前，状态机必须完全一致。"""
    world = World()
    world.add_space("hall", z_interval=[0, 3])
    world.spawn("hero", EntityType.CHARACTER, "hall",
                local=LocalTransform(origin=Vec3(x=0, z=1)),
                state={"hp": 100, "status": "alive"}, visibility=True)
    world.spawn("orc", EntityType.CHARACTER, "hall",
                state={"hp": 60, "status": "alive"}, visibility=True)

    move = world.perform_move("hero", "hall", LocalTransform(origin=Vec3(x=3, z=1)))
    attack = world.perform(
        ActionType.ATTACK, "hero", target_id="orc",
        changes={"orc": {"hp": 30, "status": "wounded"}},
        cause_ids=[move.event_id], tick=2,
    )
    death = world.perform(
        ActionType.ATTACK, "hero", target_id="orc",
        changes={"orc": {"hp": 0, "status": "dead"}},
        cause_ids=[attack.event_id], tick=3,
    )

    assert world.entities.get("orc").state == {"hp": 0, "status": "dead"}

    # 纯函数式重建：不修改当前世界
    snapshot = world.state_at(attack.event_id)
    assert snapshot["orc"] == {"hp": 60, "status": "alive"}
    assert world.entities.get("orc").state == {"hp": 0, "status": "dead"}

    # 时间旅行：回滚 Attack 及其之后的事件
    reverted = world.revert_to(attack.event_id)
    assert reverted >= 2
    assert world.entities.get("orc").state == {"hp": 60, "status": "alive"}

    # 回滚后重新推进，状态必须与原始事件流一致
    world.replay(tick=death.tick)
    assert world.entities.get("orc").state == {"hp": 0, "status": "dead"}

    # 因果链完整保留
    assert world.events.get(death.event_id).cause_ids == [attack.event_id]
    assert world.events.get(attack.event_id).cause_ids == [move.event_id]
