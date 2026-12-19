"""三个黄金场景的可复现 demo：打印关键数值，供架构师 Review。"""

from spatial_memory import (
    ActionType, EntityType, LocalTransform, TopologyType, Vec3, World,
)


def scene_1_cross_floor() -> None:
    w = World()
    w.add_space("tower", topology_type=TopologyType.LEVEL_GRID, z_interval=[0, 12])
    w.add_space("L1", parent_id="tower", z_interval=[0, 3])
    w.add_space("L2", parent_id="tower", origin=Vec3(z=3), z_interval=[0, 3])
    w.add_space("atrium", parent_id="tower", topology_type=TopologyType.VOLUME, z_interval=[0, 9])
    w.add_space("L3", parent_id="atrium", origin=Vec3(z=6), z_interval=[0, 3])
    w.spawn("hero", EntityType.CHARACTER, "L1")
    print("[1] 空间世界 Z 区间:", {s: [round(v, 3) for v in w.spaces.world_z_range(s)] for s in ("L1", "L2", "atrium", "L3")})

    # 中庭是 VOLUME（跨 L1-L3 的体积），角色可以在里面自由的 Z 高度上
    w.perform_move("hero", "atrium", local=LocalTransform(origin=Vec3(x=1, z=7.5)))
    print("[1] hero 在中庭 local z=7.5 -> 世界坐标:", w.entities.world_position("hero"))

    # 同一个物理高度，改用「三层地板」表达：local z 是相对楼板的站高
    w.perform_move("hero", "L3", local=LocalTransform(origin=Vec3(x=1, z=1.5)))
    print("[1] hero 站在 L3 local z=1.5 -> 世界坐标:", w.entities.world_position("hero"))

    # 规则楼层只接受本层站高，越界直接拒绝（z_interval 是硬约束）
    try:
        w.perform_move("hero", "L3", local=LocalTransform(origin=Vec3(z=7.5)))
    except Exception as exc:  # noqa: BLE001
        print("[1] 试图把 L3 里的局部 z 写成 7.5 被拒绝:", type(exc).__name__)

    # 整栋塔楼上抬 2 米：库里一个世界坐标都没存，全部靠 compose 重算
    w.spaces.move_space("tower", LocalTransform(origin=Vec3(z=2)))
    print("[1] 塔楼整体 +2 后 hero 世界坐标:", w.entities.world_position("hero"))


def scene_2_asymmetric_weight() -> None:
    w = World()
    w.add_space("hall", z_interval=[0, 3])
    w.spawn("A", EntityType.CHARACTER, "hall", visibility=True)
    w.spawn("B", EntityType.CHARACTER, "hall", visibility=True)
    ev = w.perform(ActionType.TALK, "A", target_id="B",
                   relations={"trust": {"ab": 9, "ba": 1}},
                   payload={"topic": "帮我打开宝箱"}, tick=1)
    w.remember("m-b", owner_id="B", subject_id="A", space_id="hall",
               event_id=ev.event_id, summary="A 向我求助", importance=1.0)
    print("[2] 权重  A→B:", w.graph.get("A", "B", "trust").ab,
          " B→A:", w.graph.get("B", "A", "trust").ab)
    tree = w.graph.high_weight_tree(kind="trust", threshold=5.0, roots=["A"])
    print("[2] A 视角 权重≥5 的树:", tree)
    for who in ("A", "B"):
        ctx = w.retrieve(who, space_id="hall")
        print(f"[2] {who} 检索上下文: 条数={len(ctx)} 首条权重={ctx[0]['relation_weight']} 打分={ctx[0]['score']:.4f}")


def scene_3_replay() -> None:
    w = World()
    w.add_space("arena", z_interval=[0, 3])
    w.spawn("hero", EntityType.CHARACTER, "arena", state={"hp": 100, "status": "alive"})
    w.spawn("orc", EntityType.CHARACTER, "arena", state={"hp": 50, "status": "alive"})
    w.tick = 1
    mv = w.perform_move("hero", "arena", local=LocalTransform(origin=Vec3(x=2)))
    atk = w.perform(ActionType.ATTACK, "hero", target_id="orc",
                    changes={"orc": {"hp": 20}}, cause_ids=[mv.event_id], tick=2)
    die = w.perform(ActionType.ATTACK, "hero", target_id="orc",
                    changes={"orc": {"hp": 0, "status": "dead"}}, cause_ids=[atk.event_id], tick=3)
    print("[3] 三连事件:", [mv.event_id, atk.event_id, die.event_id])
    print("[3] 因果祖先(上溯):", w.events.causal_ancestors(die.event_id, depth=5))
    print("[3] 因果后代(下探):", w.events.causal_descendants(mv.event_id, depth=5))
    w.revert_to(atk.event_id)
    print("[3] 回滚到 Attack 之前 orc.state:", w.entities.get("orc").state)
    print("[3] 纯函数重建 state_at(Attack):", w.state_at(atk.event_id)["orc"])
    w.replay(die.tick)
    print("[3] 再 replay 到 Die:", w.entities.get("orc").state)


if __name__ == "__main__":
    scene_1_cross_floor()
    print()
    scene_2_asymmetric_weight()
    print()
    scene_3_replay()
