# 把长期记忆装进引擎：178 条记忆的实测

> 一句话：长期记忆不再靠「整段历史留在上下文里」，而是落到 `data/agent-memory/`，
> 需要时用主体 + 空间子树 + 因果 + 权重取回 5–10 条摘要。同一批记忆全量注入 6,370 tokens，
> 检索取回 190–440 tokens，省 **93%–97%**。

## 它做了什么

把 178 个已有的长期记忆节点，逐个拆成引擎里的四件套：

| 引擎概念 | 对应到什么 |
| --- | --- |
| 空间 SpaceTree | `agent_memory` 根 + 按 layer 分出的子空间（knowledge / contextual / anchor …） |
| 实体 EntityStore | 一个节点一个实体，正文完整住进 `state.body`，摘要进 `state.summary` |
| 事件 EventLog | 一个节点一条 INTERACT 动作事件，带 `remembers` 关系边（权重 = 重要度 × 10） |
| 记忆 MemoryTree | 一条 160 字以内的记忆节点，挂事件 id，参与空间 / 因果 / 权重 / 迷雾四类剪枝 |

落盘三件：`data/agent-memory/world.db`（SQLite 快照）、`events.jsonl`（事件真源）、
`memories.jsonl`（记忆流水）。SQLite 坏了可以按 JSONL 重建。

## 检索链路

1. **空间子树剪枝**：主体在 `agent_memory` 根，只保留该子树内的记忆；
2. **因果链展开**：沿 `cause_ids` 上溯 / 下探，扩展出的节点按因果深度折减打分；
3. **权重与门槛**：`remembers` 边权重（0–10）参与打分，低于门槛的丢弃；
4. **迷雾与墓碑**：未揭示实体不进上下文，被剪枝的记忆只打墓碑、保留审计链；
5. **关键词复核**：召回后再按查询词命中数微调排序，避免引擎分数全凭重要度。

## 怎么复现

原始 178 条记忆是个人会话数据，不随仓库分发；同样的链路可以用 DSH 插件或引擎 API 直接跑：

```python
from spatial_memory import ActionType, EntityType, World

w = World()
w.add_space("agent_memory", z_interval=[0, 8])
w.spawn("lead", EntityType.CHARACTER, "agent_memory", visibility=True)
w.spawn("note_1", EntityType.ITEM, "agent_memory", visibility=True,
        state={"summary": "周二和编辑确认：先写场景 B。", "body": "……"})
ev = w.perform(ActionType.INTERACT, "lead", "note_1",
               relations={"remembers": {"ab": 8.0, "ba": 8.0}}, tick=1)
w.remember("m1", owner_id="lead", subject_id="note_1", space_id="agent_memory",
           event_id=ev.event_id, summary="先写场景 B 的决定",
           importance=0.8, relation_kind="remembers")
print(w.memory.last_stats)  # 召回后看剪枝与 token 统计
```

命令行与大规模合成基准见 [scripts/bench_100k.py](../scripts/bench_100k.py)；DSH 插件提供现成的
`spatial_memory_remember` / `spatial_memory_recall` 工具。

## 已知取舍

- 时间衰减是**惰性**的：只有被召回过的记忆才把衰减写回，事件流里不出现 DECAY 事件；
- 摘要截到 160 字，细节要读实体 `state.body`；
- 词法复核很朴素（子串计数），够用但不等于检索模型；下一步可以换成向量召回再叠加引擎剪枝。
