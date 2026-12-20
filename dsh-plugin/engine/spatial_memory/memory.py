"""记忆树：空间子树剪枝 + 因果链深度剪枝 + 双向权重打分。

对齐架构师裁决 4 / Q2 / Q3：
- memory 增加 cause_depth；检索默认「当前空间子树 + 因果上溯 2 层 / 下探 1 层」；
- 权重 w 与因果深度结合成综合打分（w 走 0-10 量纲归一）；
- Q2 衰减：**惰性计算**，绝不发 DECAY 事件；只有记忆被真正触发时才把衰减后的
  分值就地写回（"惰性实体化"），事件流保持干净；
- Q3 tombstone：普通检索（retrieve）直接过滤，审计检索（audit）不过滤。
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .config import (
    CAUSE_DOWN_DEPTH,
    CAUSE_UP_DEPTH,
    CHARS_PER_TOKEN,
    HALF_LIFE_TICKS,
    WEIGHT_MAX,
)
from .entities import EntityStore
from .events import EventLog
from .graph import RelationGraph
from .spaces import SpaceTree


class MemoryNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    owner_id: str                 # 记忆归属实体
    subject_id: str | None = None # 记忆对象：自忆时用它取对方方向的权重
    space_id: str                 # 记忆发生的空间（用于空间子树剪枝）
    event_id: str | None = None   # 关联事件（用于因果链剪枝）
    summary: str = ""
    cause_ids: list[str] = Field(default_factory=list)
    cause_depth: int = 0          # 距当前焦点的因果深度，0 = 直接经历
    prominence: float = 1.0       # 显著度：事件本身的强度
    importance: float = 1.0       # 重要度：人为权重
    tick: int = 0
    relation_kind: str = "trust"  # 用哪种关系类型的权重参与打分
    is_tombstone: bool = False    # 剪枝只打墓碑，不物理删除（保留审计链）
    extra: dict[str, Any] = Field(default_factory=dict)

    @property
    def pinned(self) -> bool:
        """工作台固定标记：写进 extra，独立于墓碑/归档。"""
        return bool(self.extra.get("pinned"))

    @property
    def archived(self) -> bool:
        """工作台归档标记：写进 extra，默认检索过滤、审计可见、可恢复。"""
        return bool(self.extra.get("archived"))

    def effective_score(
        self,
        now_tick: int,
        relation_weight: float = 0.0,
        half_life: float = HALF_LIFE_TICKS,
        cause_weight: float = 0.5,
    ) -> float:
        """综合打分：关系权重 + 时近性 + 重要度，再按因果深度折减。

        被 pin 的记忆不参与时近性衰减（recency 视为 1.0）。
        """
        elapsed = 0 if self.pinned else max(0, now_tick - self.tick)
        recency = 0.5 ** (elapsed / half_life) if half_life > 0 else 1.0
        w_norm = max(0.0, min(1.0, relation_weight / WEIGHT_MAX)) if WEIGHT_MAX else 0.0
        base = 0.45 * w_norm + 0.30 * recency + 0.25 * self.importance
        depth_factor = 1.0 / (1.0 + cause_weight * self.cause_depth)
        return base * self.prominence * depth_factor

    def tokens(self) -> float:
        return len(self.summary) / CHARS_PER_TOKEN


def _empty_stats() -> dict[str, Any]:
    return {
        "total_nodes": 0,
        "space_pruned": 0,
        "tombstone_filtered": 0,
        "archived_filtered": 0,
        "fog_filtered": 0,
        "low_weight_filtered": 0,
        "low_score_filtered": 0,
        "causal_added": 0,
        "pinned_kept": 0,
        "returned": 0,
        "baseline_tokens": 0.0,
    "candidate_tokens": 0.0,
        "returned_tokens": 0.0,
        "token_saving_ratio": 0.0,
    }


class MemoryTree:
    def __init__(self) -> None:
        self._nodes: dict[str, MemoryNode] = {}
        self.last_stats: dict[str, Any] = _empty_stats()

    def clear(self) -> None:
        """清空记忆树（从 memories.jsonl 重建前的复位，不触碰磁盘）。"""
        self._nodes.clear()

    def __len__(self) -> int:
        return len(self._nodes)

    def __contains__(self, node_id: object) -> bool:
        return str(node_id) in self._nodes

    def all(self) -> list[MemoryNode]:
        return list(self._nodes.values())

    def get(self, node_id: str) -> MemoryNode:
        return self._nodes[node_id]

    def add(self, node: MemoryNode) -> MemoryNode:
        self._nodes[node.id] = node
        return node

    def tombstone(self, node_id: str) -> MemoryNode:
        node = self._nodes[node_id].model_copy(update={"is_tombstone": True})
        self._nodes[node_id] = node
        return node

    def set_flagged(self, node_id: str, *, pinned: bool | None = None,
                    archived: bool | None = None) -> MemoryNode:
        """工作台开关：固定（不衰减）与归档（默认不检索、可恢复）。"""
        node = self._nodes[node_id]
        extra = dict(node.extra)
        if pinned is not None:
            if pinned:
                extra["pinned"] = True
            else:
                extra.pop("pinned", None)
        if archived is not None:
            if archived:
                extra["archived"] = True
            else:
                extra.pop("archived", None)
        updated = node.model_copy(update={"extra": extra})
        self._nodes[node_id] = updated
        return updated

    def edit(self, node_id: str, *, summary: str | None = None,
             importance: float | None = None) -> MemoryNode:
        """改写记忆正文或重要度；不改事件、不改审计链。"""
        node = self._nodes[node_id]
        update: dict[str, Any] = {}
        if summary is not None:
            text = str(summary).strip()
            if not text:
                raise ValueError("记忆正文不能为空")
            update["summary"] = text
        if importance is not None:
            val = float(importance)
            if not 0.0 <= val <= 1.0:
                raise ValueError("重要度必须在 0 到 1 之间")
            update["importance"] = val
        updated = node.model_copy(update=update)
        self._nodes[node_id] = updated
        return updated

    def materialize(self, node_id: str, now_tick: int, half_life: float = HALF_LIFE_TICKS) -> MemoryNode:
        """惰性实体化（裁决 Q2）：把衰减后的显著度就地写回，时间戳对齐 now。

        被 pin 的记忆不参与衰减：原样返回，不改 prominence / tick。
        """
        node = self._nodes[node_id]
        if node.pinned:
            return node
        elapsed = max(0, now_tick - node.tick)
        if elapsed == 0:
            return node
        factor = 0.5 ** (elapsed / half_life) if half_life > 0 else 1.0
        updated = node.model_copy(update={"prominence": node.prominence * factor, "tick": now_tick})
        self._nodes[node_id] = updated
        return updated

    def by_owner(self, owner_id: str, include_tombstone: bool = False) -> list[MemoryNode]:
        return [
            n for n in self._nodes.values()
            if n.owner_id == owner_id and (include_tombstone or not n.is_tombstone)
        ]

    def retrieve(
        self,
        spaces: SpaceTree,
        entities: EntityStore,
        events: EventLog,
        graph: RelationGraph,
        subject_id: str,
        now_tick: int = 0,
        space_id: str | None = None,
        causality_depth: int | tuple[int, int] | None = None,
        min_weight: float = 0.0,
        min_score: float = 0.0,
        include_hidden: bool = False,
        limit: int | None = None,
        materialize: bool = False,
        audit_mode: bool = False,
    ) -> list[dict[str, Any]]:
        """检索上下文树：空间子树剪枝 → 因果深度剪枝 → 权重/时近/重要度打分。

        剪枝算法：
        1) 空间子树剪枝：只保留 space_id 落在 focus 所在空间子树内的记忆，
           跨房间/跨楼层的历史不会被无差别全量注入；
        2) 因果深度剪枝：以命中记忆的 event 为锚，沿 cause_ids 上溯 up 层（前因）、
           下探 down 层（后果）扩展，扩展节点带 cause_depth，打分时按 1/(1+0.5*depth) 折减；
        3) 门槛剪枝：关系权重 < min_weight、综合分 < min_score 的记忆直接丢弃；
        4) 迷雾剪枝：未揭示实体的记忆不进入 AI 上下文（仍在库中，可审计）。

        audit_mode=True 是"后台审计"通道（架构师第四轮裁决 Q2）：
        跳过空间子树剪枝、权重门槛与迷雾门槛，只保留因果深度展开，
        用于回答"是什么导致了今天这个 Bug"——审计要的是跨地图的因果链，不是省 Token。
        """
        up, down = (causality_depth, CAUSE_DOWN_DEPTH) if isinstance(causality_depth, int) else (
            causality_depth or (CAUSE_UP_DEPTH, CAUSE_DOWN_DEPTH)
        )
        stats = _empty_stats()
        stats["total_nodes"] = len(self._nodes)
        # 基线 = 全量注入（不剪枝时本可塞进上下文的 token），用于算上下文精简率
        stats["baseline_tokens"] = round(sum(n.tokens() for n in self._nodes.values()), 2)

        focus = entities.get(subject_id)
        root_space = space_id or focus.space_id
        # 审计通道不按空间剪：跨地图/跨楼层的因果线索恰恰是排查要的
        space_ids = None if audit_mode else set(spaces.subtree(root_space))

        candidates: dict[str, MemoryNode] = {}
        for node in self._nodes.values():
            if node.is_tombstone and not audit_mode:
                stats["tombstone_filtered"] += 1
                continue
            if node.archived and not audit_mode:
                # 归档独立于墓碑：默认检索过滤，审计通道仍可见，随时可恢复
                stats["archived_filtered"] += 1
                continue
            if space_ids is not None and node.space_id not in space_ids:
                stats["space_pruned"] += 1
                continue
            candidates[node.id] = node

        anchors = [n.event_id for n in candidates.values() if n.event_id]
        causal_ids: dict[str, int] = {}
        for depth, eid in enumerate(events.causal_ancestors(anchors, up), start=1):
            causal_ids.setdefault(eid, depth)
        for depth, eid in enumerate(events.causal_descendants(anchors, down), start=1):
            causal_ids.setdefault(eid, depth)
        for node in self._nodes.values():
            if node.is_tombstone or node.id in candidates:
                continue
            if node.archived and not audit_mode:
                continue
            if node.event_id and node.event_id in causal_ids:
                candidates[node.id] = node.model_copy(
                    update={"cause_depth": causal_ids[node.event_id]}
                )
                stats["causal_added"] += 1

        stats["candidate_tokens"] = round(sum(n.tokens() for n in candidates.values()), 2)

        rows: list[dict[str, Any]] = []
        for node in candidates.values():
            owner = entities.get(node.owner_id) if node.owner_id in entities else None
            if (
                not audit_mode
                and owner is not None
                and not include_hidden
                and not owner.visibility
                and owner.id != subject_id
            ):
                stats["fog_filtered"] += 1
                continue
            counterpart = node.owner_id if node.owner_id != subject_id else (
                node.subject_id or node.owner_id
            )
            weight = graph.get(subject_id, counterpart, node.relation_kind).ab
            pinned = node.pinned
            # pin 的记忆绕过权重/分数门槛（空间与迷雾剪枝仍生效）
            if not audit_mode and not pinned and weight < min_weight:
                stats["low_weight_filtered"] += 1
                continue
            score = node.effective_score(now_tick, relation_weight=weight)
            if not audit_mode and not pinned and score < min_score:
                stats["low_score_filtered"] += 1
                continue
            if not audit_mode and pinned:
                stats["pinned_kept"] += 1
            rows.append({
                "memory": node,
                "score": round(score, 6),
                "relation_weight": round(weight, 3),
                "cause_depth": node.cause_depth,
                "visible": owner.visibility if owner is not None else True,
                "is_tombstone": node.is_tombstone,
            })

        rows.sort(key=lambda r: r["score"], reverse=True)
        if limit:
            rows = rows[:limit]

        if materialize:
            for row in rows:
                # 只有被真正召回的记忆才把衰减写回（惰性实体化）；pinned 不衰减
                if row["memory"].pinned:
                    continue
                touched = self.materialize(row["memory"].id, now_tick)
                row["memory"] = touched

        stats["returned"] = len(rows)
        stats["returned_tokens"] = round(sum(r["memory"].tokens() for r in rows), 2)
        baseline = stats["baseline_tokens"] or 0.0
        stats["token_saving_ratio"] = round(
            1.0 - (stats["returned_tokens"] / baseline), 4
        ) if baseline else 0.0
        self.last_stats = stats
        return rows

    def audit(
        self,
        space_id: str | None = None,
        include_tombstone: bool = True,
    ) -> list[dict[str, Any]]:
        """审计视图（裁决 Q3）：墓碑与低分记忆都在这里，永不进 AI 上下文。"""
        rows = []
        for node in self._nodes.values():
            if node.is_tombstone and not include_tombstone:
                continue
            if space_id and node.space_id != space_id:
                continue
            rows.append({
                "id": node.id,
                "owner": node.owner_id,
                "subject": node.subject_id,
                "space_id": node.space_id,
                "event_id": node.event_id,
                "prominence": round(node.prominence, 6),
                "importance": node.importance,
                "tick": node.tick,
                "cause_depth": node.cause_depth,
                "is_tombstone": node.is_tombstone,
                "pinned": node.pinned,
                "archived": node.archived,
                "relation_kind": node.relation_kind,
                "summary": node.summary,
            })
        rows.sort(key=lambda r: (r["tick"], r["id"]), reverse=True)
        return rows

    def context_tree(
        self,
        spaces: SpaceTree,
        entities: EntityStore,
        events: EventLog,
        graph: RelationGraph,
        subject_id: str,
        now_tick: int = 0,
        space_id: str | None = None,
    ) -> dict[str, Any]:
        """把检索结果组织成"上下文树"：按空间层级 + 因果链归组。"""
        rows = self.retrieve(spaces, entities, events, graph, subject_id, now_tick, space_id)
        tree: dict[str, Any] = {"focus": subject_id, "spaces": {}, "causal": [], "stats": self.last_stats}
        for row in rows:
            node: MemoryNode = row["memory"]
            tree["spaces"].setdefault(node.space_id, []).append({
                "id": node.id,
                "owner": node.owner_id,
                "summary": node.summary,
                "score": row["score"],
                "weight": row["relation_weight"],
            })
            if node.cause_depth > 0:
                tree["causal"].append({
                    "id": node.id,
                    "event_id": node.event_id,
                    "depth": node.cause_depth,
                    "score": row["score"],
                })
        return tree
