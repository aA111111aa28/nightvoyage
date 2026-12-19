"""World 门面：把空间树、实体库、事件日志、关系图、记忆树装配成一个可运行世界。"""
from __future__ import annotations

import time
from typing import Any

from .config import CORE_STATE_FIELDS
from .entities import Entity, EntityStore, EntityType
from .events import ActionType, Effect, Event, EventLog
from .geometry import LocalTransform, Vec3
from .graph import RelationGraph
from .memory import MemoryNode, MemoryTree
from .spaces import Space, SpaceTree, TopologyType


class World:
    def __init__(self) -> None:
        self.spaces = SpaceTree()
        self.entities = EntityStore(self.spaces)
        self.events = EventLog()
        self.graph = RelationGraph()
        self.memory = MemoryTree()
        self.tick: int = 0
        self._seq: int = 0

    # ---------- 构建 ----------
    def add_space(
        self,
        space_id: str,
        parent_id: str | None = None,
        origin: Vec3 | None = None,
        yaw: float = 0.0,
        z_interval: list[float] | None = None,
        topology_type: TopologyType = TopologyType.LEVEL_GRID,
        passability: dict | None = None,
    ) -> Space:
        return self.spaces.add(Space(
            id=space_id,
            parent_id=parent_id,
            topology_type=topology_type,
            local_transform=LocalTransform(origin=origin or Vec3(), yaw=yaw),
            z_interval=z_interval or [0.0, 3.0],
            passability=passability or {},
        ))

    def spawn(
        self,
        entity_id: str,
        entity_type: EntityType,
        space_id: str,
        local: LocalTransform | None = None,
        attributes: dict | None = None,
        state: dict | None = None,
        visibility: bool = False,
    ) -> Entity:
        return self.entities.add(Entity(
            id=entity_id,
            entity_type=entity_type,
            space_id=space_id,
            local_transform=local or LocalTransform(),
            attributes=attributes or {},
            state=state or {},
            visibility=visibility,
        ))

    # ---------- 动作 ----------
    def _next_id(self, action: ActionType) -> str:
        self._seq += 1
        return f"{action.value.lower()}-{self._seq:05d}"

    def perform(
        self,
        action: ActionType,
        actor_id: str,
        target_id: str | None = None,
        changes: dict[str, dict[str, Any]] | None = None,
        relations: dict[str, dict[str, Any]] | None = None,
        cause_ids: list[str] | None = None,
        payload: dict[str, Any] | None = None,
        tick: int | None = None,
    ) -> Event:
        """发一个动作级事件；状态变更折成 effects 快照，不单独发事件。"""
        use_tick = self.tick if tick is None else tick
        effects: list[Effect] = []
        patches: list[tuple[str, dict[str, Any]]] = []
        for eid, patch in (changes or {}).items():
            entity = self.entities.get(eid)
            patches.append((eid, patch))
            # 裁决 3：事件里只留核心字段快照，非核心状态不进事件（防存储膨胀）
            core_after = {k: v for k, v in patch.items() if k in CORE_STATE_FIELDS}
            effects.append(
                Effect(target_id=eid, before=entity.core_snapshot(), after=core_after)
            )

        event = Event(
            event_id=self._next_id(action),
            tick=use_tick,
            ts=time.time(),
            action_type=action,
            actor_id=actor_id,
            target_id=target_id,
            cause_ids=cause_ids or [],
            effects=effects,
            relations=relations or {},
            payload=payload or {},
        )
        self.events.append(event)
        # 业务状态按整份补丁落地；事件里只记核心字段，故非核心状态不可回放（已知取舍）
        for eid, patch in patches:
            self.entities.patch_state(eid, patch)
        self._apply_relations(event)
        self.tick = max(self.tick, use_tick)
        return event

    def perform_move(
        self,
        actor_id: str,
        space_id: str,
        local: LocalTransform,
        cause_ids: list[str] | None = None,
    ) -> Event:
        before = self.entities.get(actor_id)
        event = self.perform(
            ActionType.MOVE,
            actor_id=actor_id,
            payload={
                "from_space": before.space_id,
                "from_local": before.local_transform.model_dump(),
                "to_space": space_id,
                "to_local": local.model_dump(),
            },
            cause_ids=cause_ids,
        )
        self.entities.move(actor_id, space_id, local)
        return event

    def _apply_relations(self, event: Event) -> None:
        """事件里带的 relations 直接写进图：{"trust": {"ab": 5, "ba": 2}}，且双向强化。"""
        if not event.relations or not event.target_id:
            return
        for kind, sides in event.relations.items():
            ab_spec = sides.get("ab")
            ba_spec = sides.get("ba")
            self.graph.apply(
                event.actor_id, event.target_id, kind,
                ab_spec=ab_spec, ba_spec=ba_spec, tick=event.tick,
            )

    # ---------- 记忆 ----------
    def remember(
        self,
        node_id: str,
        owner_id: str,
        space_id: str,
        event_id: str | None = None,
        summary: str = "",
        prominence: float = 1.0,
        importance: float = 1.0,
        cause_depth: int = 0,
        relation_kind: str = "trust",
        subject_id: str | None = None,
    ) -> MemoryNode:
        cause_ids: list[str] = []
        if event_id and event_id in self.events:
            cause_ids = list(self.events.get(event_id).cause_ids)
        return self.memory.add(MemoryNode(
            id=node_id,
            owner_id=owner_id,
            subject_id=subject_id,
            space_id=space_id,
            event_id=event_id,
            summary=summary,
            cause_ids=cause_ids,
            cause_depth=cause_depth,
            prominence=prominence,
            importance=importance,
            tick=self.tick,
            relation_kind=relation_kind,
        ))

    def retrieve(self, subject_id: str, **kwargs):
        """retrieve(subject, space, causality_depth, min_weight) —— 架构师指定签名。"""
        kwargs.setdefault("now_tick", self.tick)
        return self.memory.retrieve(  # audit_mode=True 走后台审计通道
            self.spaces, self.entities, self.events, self.graph,
            subject_id, **kwargs,
        )

    def audit(self, **kwargs):
        """审计视图：墓碑与低分记忆可查，但不进 AI 上下文。"""
        return self.memory.audit(**kwargs)

    # ---------- 回放 ----------
    def state_at(self, event_id: str) -> dict[str, dict[str, Any]]:
        return self.events.state_at(event_id)

    def revert_to(self, event_id: str) -> int:
        return self.events.revert_to(self.entities, event_id)

    def replay(self, tick: int | None = None) -> int:
        return self.events.replay_effects(self.entities, tick)
