"""第二轮裁决的契约测试：增量权重、核心状态快照、审计视图、惰性实体化。"""
import pytest

from spatial_memory import (
    ActionType, EntityType, LocalTransform, Vec3, World,
)
from spatial_memory.config import CORE_STATE_FIELDS, WEIGHT_MAX


def _world() -> World:
    w = World()
    w.add_space("hall", z_interval=[0, 3])
    w.spawn("A", EntityType.CHARACTER, "hall", visibility=True, state={"hp": 100, "status": "alive"})
    w.spawn("B", EntityType.CHARACTER, "hall", visibility=True)
    return w


def test_weight_delta_is_saturating_not_absolute():
    """Q1：事件里的数字是增量，走饱和曲线；重复累加永不爆表。"""
    w = _world()
    w.perform(ActionType.TALK, "A", target_id="B",
              relations={"trust": {"ab": 9}}, tick=1)
    assert w.graph.get("A", "B", "trust").ab == pytest.approx(9.0)   # 第一次：0 -> 9
    # 第二次再 +9：9 + 0.9*(10-9) = 9.9，而不是 18
    w.perform(ActionType.TALK, "A", target_id="B",
              relations={"trust": {"ab": 9}}, tick=2)
    assert w.graph.get("A", "B", "trust").ab == pytest.approx(9.9)
    assert w.graph.get("A", "B", "trust").ab < WEIGHT_MAX


def test_weight_set_overrides_for_plot_twist():
    """Q1：剧情硬转折用 {"set": n} 绝对覆盖。"""
    w = _world()
    w.perform(ActionType.TALK, "A", target_id="B",
              relations={"trust": {"ab": 8, "ba": 2}}, tick=1)
    w.perform(ActionType.TALK, "A", target_id="B",
              relations={"trust": {"ab": {"set": 0}, "ba": 2}}, tick=2)
    assert w.graph.get("A", "B", "trust").ab == pytest.approx(0.0)
    # ba 侧仍是增量：2 + 0.2*(10-2) = 3.6
    assert w.graph.get("A", "B", "trust").ba == pytest.approx(3.6)


def test_effects_only_store_core_state_fields():
    """裁决 3：effect.before/after 只存核心字段，别把整个 state 塞进去。"""
    w = _world()
    w.entities.set_attributes("A", {"size": "medium"})
    w.entities.patch_state("A", {"mood": "calm", "hp": 100})
    ev = w.perform(ActionType.ATTACK, "A", target_id="B",
                   changes={"A": {"hp": 90, "mood": "angry"}}, tick=1)
    effect = ev.effects[0]
    assert set(effect.after) <= set(CORE_STATE_FIELDS)
    assert effect.after == {"hp": 90}
    # 非核心字段不写进事件，但业务上仍按补丁合并
    assert w.entities.get("A").state["mood"] == "angry"
    assert w.entities.get("A").state["hp"] == 90


def test_replay_roundtrip_with_core_snapshots():
    w = _world()
    w.entities.patch_state("B", {"hp": 30, "status": "alive"})
    atk = w.perform(ActionType.ATTACK, "A", target_id="B", changes={"B": {"hp": 0, "status": "dead"}}, tick=1)
    assert w.entities.get("B").state["hp"] == 0
    w.revert_to(atk.event_id)
    assert w.entities.get("B").state["hp"] == 30
    assert w.entities.get("B").state["status"] == "alive"


def test_audit_view_keeps_tombstones_out_of_context():
    """Q3：墓碑进审计视图，但不进 AI 上下文。"""
    w = _world()
    w.remember("m1", owner_id="B", subject_id="A", space_id="hall", summary="A 帮过我")
    w.remember("m2", owner_id="B", subject_id="A", space_id="hall", summary="小事，忘了")
    w.memory.tombstone("m2")

    ctx = w.retrieve("A", space_id="hall")
    assert [r["memory"].id for r in ctx] == ["m1"]

    audit = w.audit()
    assert {r["id"] for r in audit} == {"m1", "m2"}
    assert next(r for r in audit if r["id"] == "m2")["is_tombstone"] is True


def test_retrieval_stats_report_pruning_and_token_saving():
    """检索日志要能量化「上下文精简率」。"""
    w = _world()
    w.add_space("vault", z_interval=[0, 3])
    w.remember("near", owner_id="B", subject_id="A", space_id="hall", summary="很近的事" * 20)
    w.remember("far", owner_id="B", subject_id="A", space_id="vault", summary="很远的事" * 20)
    w.remember("tomb", owner_id="B", subject_id="A", space_id="hall", summary="已遗忘" * 20)
    w.memory.tombstone("tomb")

    rows = w.retrieve("A", space_id="hall")
    stats = w.memory.last_stats
    assert len(rows) == 1
    assert stats["total_nodes"] == 3
    assert stats["space_pruned"] >= 1        # vault 落在子树外
    assert stats["tombstone_filtered"] == 1
    assert 0.0 < stats["token_saving_ratio"] <= 1.0


def test_audit_mode_skips_space_and_weight_pruning():
    """Q2（第四轮）：审计通道只做因果展开，不按空间/权重剪枝。"""
    w = World()
    w.add_space("hall", z_interval=[0, 3])
    w.add_space("vault", z_interval=[0, 3])
    w.spawn("A", EntityType.CHARACTER, "hall")
    w.spawn("B", EntityType.CHARACTER, "vault", visibility=False)
    w.remember("m1", owner_id="B", subject_id="A", space_id="vault", summary="跨地图线索")

    assert w.retrieve("A", space_id="hall") == []          # 前台：跨空间 + 迷雾，剪掉
    audit_rows = w.retrieve("A", space_id="hall", audit_mode=True)
    assert [r["memory"].id for r in audit_rows] == ["m1"]  # 后台：照常展开


def test_materialize_writes_back_decayed_prominence():
    """Q2：惰性实体化 —— 只有被真正召回的记忆才写回衰减。"""
    w = _world()
    node = w.remember("m1", owner_id="B", subject_id="A", space_id="hall", summary="旧事")
    w.tick = 30
    w.retrieve("A", space_id="hall", materialize=True)
    refreshed = w.memory.get(node.id)
    assert refreshed.prominence == pytest.approx(0.5, rel=1e-6)
    assert refreshed.tick == 30
