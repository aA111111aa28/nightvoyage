"""派生索引：事件流是唯一真相，这里的一切都可以随时重建。

为什么需要它（架构师裁决 C）：事件溯源为了"绝对一致性"牺牲了查询速度，
所以所有高频查询都走派生索引 —— 索引丢了没关系，replay 一遍就能重建。

索引内容：
- space_to_entities : space_id -> [entity_id]（含子树展开）
- entity_to_events  : entity_id -> [event_id]（actor / target / effects 三个来源）
- weight_index      : (subject_id, edge_kind) -> [(other, ab, ba)] 按 ab 降序
- memory_by_space   : space_id -> [memory_id]
- memory_by_event   : event_id -> [memory_id]
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

from .entities import EntityStore
from .events import EventLog
from .graph import RelationGraph
from .memory import MemoryTree
from .spaces import SpaceTree


class DerivedIndex:
    """可重建的查询索引；任何写操作后调 rebuild() 或增量方法即可。"""

    def __init__(
        self,
        spaces: SpaceTree,
        entities: EntityStore,
        events: EventLog,
        graph: RelationGraph,
        memory: MemoryTree,
    ) -> None:
        self.spaces = spaces
        self.entities = entities
        self.events = events
        self.graph = graph
        self.memory = memory

        self.space_to_entities: dict[str, list[str]] = {}
        self.entity_to_events: dict[str, list[str]] = {}
        self.weight_index: dict[tuple[str, str], list[tuple[str, float, float]]] = {}
        self.memory_by_space: dict[str, list[str]] = {}
        self.memory_by_event: dict[str, list[str]] = {}

    # ---------- 构建 ----------
    def rebuild(self) -> "DerivedIndex":
        self.space_to_entities = defaultdict(list)
        for entity in self.entities.all():
            self.space_to_entities[entity.space_id].append(entity.id)

        self.entity_to_events = defaultdict(list)
        for event in self.events.all():
            if event.actor_id:
                self.entity_to_events[event.actor_id].append(event.event_id)
            if event.target_id:
                self.entity_to_events[event.target_id].append(event.event_id)
            for effect in event.effects:
                self.entity_to_events[effect.target_id].append(event.event_id)

        self.weight_index = defaultdict(list)
        for edge in self.graph.all():
            for kind, pair in edge.relations.items():
                self.weight_index[(edge.source_id, kind)].append(
                    (edge.target_id, pair.ab, pair.ba)
                )
                # ba 视角：从 target 出发看 source，权重正好反过来
                self.weight_index[(edge.target_id, kind)].append(
                    (edge.source_id, pair.ba, pair.ab)
                )
        for rows in self.weight_index.values():
            rows.sort(key=lambda r: r[1], reverse=True)

        self.memory_by_space = defaultdict(list)
        self.memory_by_event = defaultdict(list)
        for node in self.memory.all():
            self.memory_by_space[node.space_id].append(node.id)
            if node.event_id:
                self.memory_by_event[node.event_id].append(node.id)
        return self

    # ---------- 查询 ----------
    def entities_in_subtree(self, space_id: str) -> list[str]:
        out: list[str] = []
        for sid in self.spaces.subtree(space_id):
            out.extend(self.space_to_entities.get(sid, ()))
        return out

    def events_of(self, entity_id: str) -> list[str]:
        return list(self.entity_to_events.get(entity_id, ()))

    def top_relations(
        self, subject_id: str, kind: str, min_weight: float = 0.0, limit: int | None = None
    ) -> list[dict[str, Any]]:
        """不对称关系检索：按 (subject, kind) 复合键直接取，不用扫全图。"""
        rows = [
            {"other": other, "out": ab, "in": ba}
            for other, ab, ba in self.weight_index.get((subject_id, kind), ())
            if ab >= min_weight
        ]
        return rows[:limit] if limit else rows

    def memories_of_event(self, event_id: str) -> list[str]:
        return list(self.memory_by_event.get(event_id, ()))

    def stats(self) -> dict[str, int]:
        return {
            "spaces_with_entities": len(self.space_to_entities),
            "entities_indexed": sum(len(v) for v in self.space_to_entities.values()),
            "entities_with_events": len(self.entity_to_events),
            "events_indexed": sum(len(v) for v in self.entity_to_events.values()),
            "weight_rows": sum(len(v) for v in self.weight_index.values()),
            "memory_nodes_indexed": sum(len(v) for v in self.memory_by_space.values()),
        }
