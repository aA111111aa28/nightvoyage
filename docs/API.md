# API 手册

## World（门面）

```python
World()
```
| 成员 | 说明 |
| --- | --- |
| `add_space(id, parent_id=None, topology_type=LEVEL_GRID, origin=None, yaw=0.0, z_interval=None, passability=None)` | 建空间；只存相对父空间的局部变换 |
| `spawn(entity_id, entity_type, space_id, local=None, attributes=None, state=None, visibility=True)` | 建实体；越界会抛 `PassageError` |
| `perform(action_type, actor_id, target_id=None, changes=None, relations=None, cause_ids=None, payload=None, tick=None)` | 发动作级事件；`changes` 折成 effects |
| `perform_move(actor_id, space_id, local, cause_ids=None)` | 移动并记录 from/to |
| `remember(node_id, owner_id, subject_id=None, space_id=None, event_id=None, summary="", importance=0.5, relation_kind="trust")` | 写记忆 |
| `retrieve(subject_id, **kwargs)` | 检索，透传 `MemoryTree.retrieve` |
| `audit(space_id=None)` | 审计视图（含墓碑，不剪枝） |
| `state_at(event_id)` | 纯函数重建某事件前的状态 |
| `revert_to(event_id)` | 倒序回滚 effects 的 before |
| `replay(tick=None)` | 正向重放 effects 的 after |
| `tick` / `_seq` | 逻辑时钟与事件序号（自动维护） |

## MemoryTree.retrieve

```python
retrieve(spaces, entities, events, graph,
         subject_id, now_tick=0, space_id=None,
         causality_depth=None, min_weight=0.0, min_score=0.0,
         include_hidden=False, limit=None, materialize=False,
         audit_mode=False)
```
- `causality_depth`：`int`（下探固定 1 层）或 `(up, down)`，默认 `(2, 1)`
- `materialize=True`：命中的记忆把衰减后的显著度写回（惰性实体化）
- `audit_mode=True`：跳过空间子树剪枝、权重门槛与迷雾门槛，仅保留因果展开，并返回墓碑
- 返回行结构：`{memory, score, relation_weight, cause_depth, visible, is_tombstone}`
- `memory.last_stats`：`total_nodes / baseline_tokens / space_pruned / tombstone_filtered /
  fog_filtered / low_weight_filtered / low_score_filtered / causal_added / returned /
  candidate_tokens / returned_tokens / token_saving_ratio`

## RelationGraph

| 方法 | 说明 |
| --- | --- |
| `get(a, b, kind)` | 返回 `DirectionalWeights(ab, ba)` |
| `set(a, b, kind, ab, ba, tick=0)` | 绝对覆盖 |
| `apply(a, b, kind, ab_spec, ba_spec, tick=0)` | 增量（数字 / `"+2"`）或 `{"set": n}` |
| `strengthen / weaken` | 饱和强化 / 削弱 |
| `neighbors(a, kind, min_weight)` | 按阈值降序 |
| `high_weight_tree(a, kind, min_weight)` | 导出权重树 |
| `decay_to(tick, half_life=30)` | 惰性衰减快照 |

## EventLog

| 方法 | 说明 |
| --- | --- |
| `append(event)` | 幂等追加；cause 必须已存在且 tick 不晚于结果 |
| `state_at(event_id)` | 纯函数重建 |
| `revert_to(entities, event_id)` / `replay_effects(entities, tick=None)` | 时间旅行 |
| `causal_ancestors(ids, depth)` / `causal_descendants(ids, depth)` | 因果双向遍历（反向索引加速） |
| `iter_until(tick)` | 按 tick 截断遍历 |

## 持久化

```python
from spatial_memory.persistence import JsonlEventSink, SqliteStore

store = SqliteStore("world.db", "events.jsonl")   # 第二个参数省略则只写库
store.save_world(world)      # 事件 INSERT OR IGNORE，绝不 UPDATE
loaded = store.load_world()  # 从 SQLite + JSONL 重建
```
SQLite 五表：`spaces / entities / events / memory / edges`；事件流以 JSONL 为唯一真源。

## 配置（config.py）

| 常量 | 值 | 含义 |
| --- | --- | --- |
| `WEIGHT_MAX` | 10.0 | 权重上限（0-10 量纲） |
| `HALF_LIFE_TICKS` | 30.0 | 衰减半衰期（游戏内 tick） |
| `CAUSE_UP_DEPTH` / `CAUSE_DOWN_DEPTH` | 2 / 1 | 因果剪枝默认深度 |
| `CORE_STATE_FIELDS` | hp/status/position/alive/attitude | 进事件快照的核心字段 |
| `CHARS_PER_TOKEN` | 2.0 | token 估算（中文场景） |
| `DECAY_FLOOR` | 1e-6 | 分数下限 |
