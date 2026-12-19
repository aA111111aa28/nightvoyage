"""事件机制：追加式日志 + 双轨时间 + 因果 DAG + 可回放 effects。

对齐架构师定义：
- event_id / tick / ts / action_type / cause_ids / effects / relations
- 只发动作级事件；属性变更作为 effect 记录，不单独发事件
- effect 结构 {target_id, before, after}，before/after 为实体 state 快照，支持时间旅行
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Iterable

from pydantic import BaseModel, ConfigDict, Field

from .entities import EntityStore


class ActionType(str, Enum):
    MOVE = "MOVE"
    ATTACK = "ATTACK"
    TALK = "TALK"
    INTERACT = "INTERACT"


class Effect(BaseModel):
    """状态变更：target_id + before + after（完整 state 快照，便于原样回滚）。"""

    model_config = ConfigDict(extra="forbid")

    target_id: str
    before: dict[str, Any] = Field(default_factory=dict)
    after: dict[str, Any] = Field(default_factory=dict)


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    tick: int
    ts: float = 0.0
    action_type: ActionType
    actor_id: str
    target_id: str | None = None
    cause_ids: list[str] = Field(default_factory=list)
    effects: list[Effect] = Field(default_factory=list)
    relations: dict[str, dict[str, Any]] = Field(default_factory=dict)
    payload: dict[str, Any] = Field(default_factory=dict)

    def relation_pair(self, kind: str) -> tuple[float, float]:
        pair = self.relations.get(kind, {})
        return float(pair.get("ab", 0.0)), float(pair.get("ba", 0.0))


class EventLog:
    """追加式事件日志：只 append，不 update，不 delete。

    幂等：同一 event_id 重复 append 返回已有事件，不产生第二条。
    因果 DAG：cause_ids 必须指向已存在的事件，故结构上无环。
    """

    def __init__(self) -> None:
        self._events: list[Event] = []
        self._index: dict[str, Event] = {}
        # 反向因果索引：cause_id -> 直接后果 id 列表（因果深度剪枝的加速结构）
        self._succ: dict[str, list[str]] = {}
        # event_id -> 在 _events 中的下标（回滚/回放定位不再线性扫描）
        self._positions: dict[str, int] = {}

    def clear(self) -> None:
        """清空日志与全部索引（从流水重建前的复位，不触碰磁盘）。"""
        self._events.clear()
        self._index.clear()
        self._succ.clear()
        self._positions.clear()

    def __len__(self) -> int:
        return len(self._events)

    def __iter__(self):
        return iter(self._events)

    def all(self) -> list[Event]:
        return list(self._events)

    def get(self, event_id: str) -> Event:
        try:
            return self._index[event_id]
        except KeyError:
            raise KeyError(f"未知事件: {event_id}") from None

    def __contains__(self, event_id: object) -> bool:
        return event_id in self._index

    def append(self, event: Event) -> Event:
        existing = self._index.get(event.event_id)
        if existing is not None:
            return existing
        for cause in event.cause_ids:
            if cause not in self._index:
                raise ValueError(f"事件 {event.event_id} 引用了不存在的前因 {cause}")
            if self._index[cause].tick > event.tick:
                raise ValueError(f"前因 {cause} 的 tick 晚于结果 {event.event_id}")
        self._events.append(event)
        self._index[event.event_id] = event
        self._positions[event.event_id] = len(self._events) - 1
        for cause in event.cause_ids:
            self._succ.setdefault(cause, []).append(event.event_id)
        return event

    def tick_range(self) -> tuple[int, int]:
        if not self._events:
            return 0, 0
        ticks = [e.tick for e in self._events]
        return min(ticks), max(ticks)

    # ---------- 回放 ----------
    def iter_until(self, tick: int | None = None):
        for e in self._events:
            if tick is not None and e.tick > tick:
                return
            yield e

    def index_of(self, event_id: str) -> int:
        pos = self._positions.get(event_id)
        if pos is None:
            raise KeyError(f"未知事件: {event_id}")
        return pos

    def replay_effects(self, entities: EntityStore, tick: int | None = None) -> int:
        """按事件顺序重放 effects 的 after，把实体状态推进到 tick。"""
        applied = 0
        for event in self.iter_until(tick):
            for effect in event.effects:
                if effect.target_id in entities:
                    entities.patch_state(effect.target_id, effect.after)
                    applied += 1
        return applied

    def revert_to(self, entities: EntityStore, event_id: str) -> int:
        """时间旅行：把该事件及其之后事件的 effects 按倒序回滚到 before。

        用于验证"事件溯源 = 绝对一致性"：任意历史点都能精确重放。
        """
        start = self.index_of(event_id)
        reverted = 0
        for event in reversed(self._events[start:]):
            for effect in reversed(event.effects):
                if effect.target_id in entities:
                    entities.patch_state(effect.target_id, effect.before)
                    reverted += 1
        return reverted

    def state_at(self, event_id: str) -> dict[str, dict[str, Any]]:
        """纯函数式重建：返回该事件发生前一刻，受影响实体的状态。"""
        start = self.index_of(event_id)
        state: dict[str, dict[str, Any]] = {}
        for event in self._events[:start]:
            for effect in event.effects:
                state[effect.target_id] = {**state.get(effect.target_id, {}), **effect.after}
        for effect in self._events[start].effects:
            state[effect.target_id] = {**state.get(effect.target_id, {}), **effect.before}
        return state

    # ---------- 因果 ----------
    def causes_of(self, event_id: str) -> list[Event]:
        return [self.get(c) for c in self.get(event_id).cause_ids]

    def consequences_of(self, event_id: str) -> list[Event]:
        """直接后果：走反向索引，O(出度) 而非 O(全表)。"""
        return [self._index[cid] for cid in self._succ.get(event_id, [])]

    def causal_ancestors(self, event_ids: str | Iterable[str], depth: int) -> list[str]:
        """向上追溯 depth 层前因（BFS，去重，不含起点）。"""
        seeds = [event_ids] if isinstance(event_ids, str) else list(event_ids)
        seen: set[str] = set(seeds)
        frontier = list(seeds)
        ordered: list[str] = []
        for _ in range(depth):
            nxt: list[str] = []
            for eid in frontier:
                for cause in self.get(eid).cause_ids:
                    if cause not in seen:
                        seen.add(cause)
                        ordered.append(cause)
                        nxt.append(cause)
            frontier = nxt
            if not frontier:
                break
        return ordered

    def causal_descendants(self, event_ids: str | Iterable[str], depth: int) -> list[str]:
        """向下追溯 depth 层后果。"""
        seeds = [event_ids] if isinstance(event_ids, str) else list(event_ids)
        seen: set[str] = set(seeds)
        frontier = list(seeds)
        ordered: list[str] = []
        for _ in range(depth):
            nxt: list[str] = []
            for eid in frontier:
                for child in self.consequences_of(eid):
                    if child.event_id not in seen:
                        seen.add(child.event_id)
                        ordered.append(child.event_id)
                        nxt.append(child.event_id)
            frontier = nxt
            if not frontier:
                break
        return ordered
