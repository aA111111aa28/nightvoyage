"""10 万条事件基准：生成 / 回放 / 落库 / 重建 / 检索 的耗时与内存。

架构师第三轮任务 3)：「跑 10 万条事件回放和检索的基准，把耗时和内存占用发我」。
用法：.venv\\Scripts\\python.exe scripts\\bench_100k.py [--events 100000]
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from spatial_memory import (  # noqa: E402
    ActionType, EntityType, LocalTransform, Vec3, World,
)
from spatial_memory.index import DerivedIndex  # noqa: E402
from spatial_memory.persistence import SqliteStore  # noqa: E402

N_ENTITIES = 2000
N_SPACES = 120
KINDS = ("trust", "fear")


def build_world(n_events: int) -> tuple[World, list[str]]:
    world = World()
    world.add_space("world", z_interval=[0, 60])
    for i in range(N_SPACES):
        world.add_space(
            f"s{i}", parent_id="world",
            z_interval=[(i % 12) * 4, (i % 12) * 4 + 4],
        )
    def base_z(space_i: int) -> float:
        return float(((space_i % N_SPACES) % 12) * 4) + 0.5

    for i in range(N_ENTITIES):
        world.spawn(
            f"e{i}", EntityType.CHARACTER if i % 3 else EntityType.ITEM,
            f"s{i % N_SPACES}",
            local=LocalTransform(origin=Vec3(z=base_z(i))),
            state={"hp": 100, "status": "alive"},
            visibility=(i % 7 != 0),
        )
    ids: list[str] = []
    for n in range(n_events):
        actor = f"e{n % N_ENTITIES}"
        target = f"e{(n * 7 + 13) % N_ENTITIES}"
        if target == actor:
            target = f"e{(n + 1) % N_ENTITIES}"
        cause = [ids[-1]] if ids and n % 5 == 0 else []
        kind = KINDS[n % len(KINDS)]
        if n % 4 == 0:
            move_i = (n * 3) % N_SPACES
            ev = world.perform_move(actor, f"s{move_i}",
                                    LocalTransform(origin=Vec3(z=base_z(move_i))),
                                    cause_ids=cause)
        elif n % 4 == 1:
            ev = world.perform(ActionType.ATTACK, actor, target_id=target,
                               changes={target: {"hp": max(0, 100 - n % 100)}},
                               relations={kind: {"ab": 2, "ba": 1}}, cause_ids=cause, tick=n)
        elif n % 4 == 2:
            ev = world.perform(ActionType.TALK, actor, target_id=target,
                               relations={kind: {"ab": 3}}, payload={"topic": "trade"}, cause_ids=cause, tick=n)
        else:
            ev = world.perform(ActionType.INTERACT, actor, target_id=target,
                               relations={"trust": {"ab": 1}}, cause_ids=cause, tick=n)
        ids.append(ev.event_id)
        if n % 10 == 0:
            world.remember(
                f"m{n}", owner_id=actor, subject_id=target,
                space_id=f"s{(n * 7 + 3) % N_SPACES}", event_id=ev.event_id,
                summary=f"记忆 {n}：" + "事件细节" * 30,
            )
    return world, ids


def timed(label: str, fn):
    tracemalloc.start()
    t0 = time.perf_counter()
    out = fn()
    dt = time.perf_counter() - t0
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"  {label:<28}{dt * 1000:>10.1f} ms{peak / 1024 / 1024:>10.1f} MB peak")
    return out, dt


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", type=int, default=100_000)
    ap.add_argument("--queries", type=int, default=200)
    args = ap.parse_args()
    n = args.events

    print(f"[1/6] 生成 {n} 条事件 / {N_ENTITIES} 实体 / {N_SPACES} 空间")
    (world, ids), gen_dt = timed("生成事件流", lambda: build_world(n))
    print(f"  事件={len(world.events)} 记忆={len(world.memory)} 边={len(world.graph.all())}")

    print("[2/6] 回放（全量 state_at 重建 + 倒序 revert）")
    _, replay_dt = timed("state_at 全量重建", lambda: world.state_at(ids[-1]))

    print("[3/6] 落库（SQLite 快照 + JSONL 追加）")
    tmp = Path(os.environ.get("TEMP", ".")) / "spatial-memory-bench"
    tmp.mkdir(parents=True, exist_ok=True)
    for stale in (tmp / "bench.db", tmp / "bench.jsonl"):
        if stale.exists():
            stale.unlink()
    store = SqliteStore(tmp / "bench.db", tmp / "bench.jsonl")
    stats, save_dt = timed("save_world", lambda: store.save_world(world))
    size_db = (tmp / "bench.db").stat().st_size / 1024 / 1024
    size_jsonl = (tmp / "bench.jsonl").stat().st_size / 1024 / 1024
    print(f"  SQLite={size_db:.1f} MB  JSONL={size_jsonl:.1f} MB  {stats}")

    print("[4/6] 从盘重建世界")
    loaded, load_dt = timed("load_world", lambda: store.load_world())
    store.close()

    print("[5/6] 派生索引重建 + 检索")
    idx, idx_dt = timed("DerivedIndex.rebuild",
                        lambda: DerivedIndex(loaded.spaces, loaded.entities, loaded.events,
                                             loaded.graph, loaded.memory).rebuild())
    print(f"  {idx.stats()}")
    def do_queries():
        rows = 0
        for i in range(args.queries):
            space_i = (i * 37) % N_SPACES
            subj = f"e{space_i % N_ENTITIES}"
            got = loaded.retrieve(subj, space_id=f"s{space_i}", min_weight=0.0)
            rows += len(got)
        return rows

    total_rows, qry_dt = timed(f"retrieve × {args.queries}", do_queries)
    per_q = qry_dt / args.queries * 1000
    st = loaded.memory.last_stats

    print("[6/6] 上下文精简率")
    print(f"  单次检索平均 {per_q:.2f} ms，命中 {total_rows / args.queries:.1f} 条/次")
    print(f"  基线 token={st['baseline_tokens']:.0f}  返回 token={st['returned_tokens']:.0f}  "
          f"精简率={st['token_saving_ratio'] * 100:.1f}%")
    print(f"  剪枝明细：空间子树 {st['space_pruned']} / 墓碑 {st['tombstone_filtered']} / "
          f"迷雾 {st['fog_filtered']} / 低权重 {st['low_weight_filtered']} 低分 {st['low_score_filtered']}")

    print("\n汇总")
    print(f"  {'生成':<10}{gen_dt * 1000:>9.0f} ms")
    print(f"  {'回放':<10}{replay_dt * 1000:>9.0f} ms")
    print(f"  {'落库':<10}{save_dt * 1000:>9.0f} ms")
    print(f"  {'重建':<10}{load_dt * 1000:>9.0f} ms")
    print(f"  {'索引':<10}{idx_dt * 1000:>9.0f} ms")
    print(f"  {'检索/次':<10}{per_q:>9.2f} ms")


if __name__ == "__main__":
    main()
