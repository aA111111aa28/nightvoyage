"""双向权重图：一条边两个方向权重、多关系类型各存一份。

对齐架构师裁决 B 与字段示例：
    relations = {"familiarity": {"ab": 8, "ba": 3}, "trust": {"ab": 2, "ba": 9}}
- 无向去重：边按 (min(a,b), max(a,b)) 唯一，防止两条有向边数据打架；
- 允许不对称：ab 与 ba 各自独立演化，"单相思/仇恨"天然可表达；
- 量纲 0-10（见 config.WEIGHT_MAX）；
- 强化饱和累加、衰减按 tick 半衰期。
"""
from __future__ import annotations

from typing import Iterable

from pydantic import BaseModel, ConfigDict, Field

from .config import DECAY_FLOOR, HALF_LIFE_TICKS, WEIGHT_MAX, WEIGHT_MIN


class DirectionalWeights(BaseModel):
    """一个关系类型的双向权重，ab = source 对 target 的观感，ba = 反向。"""

    model_config = ConfigDict(extra="forbid")

    ab: float = 0.0
    ba: float = 0.0

    def clamped(self) -> "DirectionalWeights":
        return DirectionalWeights(
            ab=min(WEIGHT_MAX, max(WEIGHT_MIN, self.ab)),
            ba=min(WEIGHT_MAX, max(WEIGHT_MIN, self.ba)),
        )


class Edge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str
    target_id: str
    relations: dict[str, DirectionalWeights] = Field(default_factory=dict)
    created_tick: int = 0
    updated_tick: int = 0

    @property
    def key(self) -> tuple[str, str]:
        return edge_key(self.source_id, self.target_id)


def edge_key(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a <= b else (b, a)


class RelationGraph:
    def __init__(self) -> None:
        self._edges: dict[tuple[str, str], Edge] = {}

    def __len__(self) -> int:
        return len(self._edges)

    def all(self) -> list[Edge]:
        return list(self._edges.values())

    def edge(self, a: str, b: str) -> Edge | None:
        return self._edges.get(edge_key(a, b))

    def ensure(self, a: str, b: str, tick: int = 0) -> Edge:
        key = edge_key(a, b)
        edge = self._edges.get(key)
        if edge is None:
            edge = Edge(source_id=key[0], target_id=key[1], created_tick=tick, updated_tick=tick)
            self._edges[key] = edge
        return edge

    def get(self, a: str, b: str, kind: str) -> DirectionalWeights:
        """按 a 的视角返回权重：ab 是 a→b，ba 是 b→a。"""
        edge = self.edge(a, b)
        if edge is None:
            return DirectionalWeights()
        pair = edge.relations.get(kind)
        if pair is None:
            return DirectionalWeights()
        first_is_a = edge.source_id == a
        return DirectionalWeights(ab=pair.ab if first_is_a else pair.ba,
                                  ba=pair.ba if first_is_a else pair.ab)

    def set(self, a: str, b: str, kind: str, ab: float, ba: float, tick: int = 0) -> Edge:
        edge = self.ensure(a, b, tick)
        first_is_a = edge.source_id == a
        pair = DirectionalWeights(ab=ab if first_is_a else ba,
                                  ba=ba if first_is_a else ab).clamped()
        edge.relations[kind] = pair
        edge.updated_tick = tick
        return edge

    @staticmethod
    def parse_weight_spec(spec: float | str | dict) -> tuple[str, float]:
        """解析事件里的权重写法（架构师裁决 Q1）。

        - 数字  2 / "+2"   -> 增量 δ：w' = w + δ/10 * (W_max - w)（δ 为负时按比例削减）
        - {"set": 0}       -> 绝对覆盖（剧情硬转折，如"背叛"）
        """
        if isinstance(spec, dict):
            if "set" not in spec:
                raise ValueError(f"权重字典只允许 {{'set': n}} 形式，收到 {spec!r}")
            return "set", float(spec["set"])
        if isinstance(spec, str):
            return "delta", float(spec.strip().lstrip("+"))
        return "delta", float(spec)

    def apply(
        self,
        a: str,
        b: str,
        kind: str,
        ab_spec: float | str | dict | None = None,
        ba_spec: float | str | dict | None = None,
        tick: int = 0,
    ) -> Edge:
        """按事件里的 relations 写法更新一条边的某个关系类型。

        增量为主、绝对覆盖为辅：增量走饱和曲线（永不爆表），
        {"set": n} 直接钉死某一侧，另一侧保持原有演化。
        """
        pair = self.get(a, b, kind)
        new: list[float] = []
        for current, spec in ((pair.ab, ab_spec), (pair.ba, ba_spec)):
            if spec is None:
                new.append(current)
                continue
            mode, value = self.parse_weight_spec(spec)
            if mode == "set":
                new.append(value)
                continue
            delta = value / WEIGHT_MAX  # 0-10 量纲 -> 比例，便于饱和公式
            new.append(
                current + delta * (WEIGHT_MAX - current) if delta >= 0
                else current + delta * current
            )
        return self.set(a, b, kind, new[0], new[1], tick)

    def strengthen(
        self,
        a: str,
        b: str,
        kind: str,
        delta: float,
        tick: int = 0,
        forward: bool = True,
        backward: bool = False,
    ) -> Edge:
        """饱和强化：w' = w + delta * (W_max - w)，永不越界。"""
        pair = self.get(a, b, kind)
        new_ab = pair.ab + delta * (WEIGHT_MAX - pair.ab) if forward else pair.ab
        new_ba = pair.ba + delta * (WEIGHT_MAX - pair.ba) if backward else pair.ba
        return self.set(a, b, kind, new_ab, new_ba, tick)

    def weaken(self, a: str, b: str, kind: str, delta: float, tick: int = 0,
               forward: bool = True, backward: bool = False) -> Edge:
        pair = self.get(a, b, kind)
        new_ab = max(WEIGHT_MIN, pair.ab - delta) if forward else pair.ab
        new_ba = max(WEIGHT_MIN, pair.ba - delta) if backward else pair.ba
        return self.set(a, b, kind, new_ab, new_ba, tick)

    def decay_to(self, tick: int, half_life: float = HALF_LIFE_TICKS) -> int:
        """把全部边衰减到 tick：w *= 0.5^((tick - updated_tick) / half_life)。"""
        touched = 0
        for edge in self._edges.values():
            elapsed = tick - edge.updated_tick
            if elapsed <= 0:
                continue
            factor = 0.5 ** (elapsed / half_life)
            for kind, pair in list(edge.relations.items()):
                edge.relations[kind] = DirectionalWeights(
                    ab=pair.ab * factor, ba=pair.ba * factor
                ).clamped()
            edge.updated_tick = tick
            touched += 1
        return touched

    def neighbors(
        self,
        node_id: str,
        kind: str | None = None,
        min_weight: float = 0.0,
        outgoing: bool = True,
    ) -> list[tuple[str, float, DirectionalWeights]]:
        """按权重阈值取邻接：返回 (邻居, 方向权重, 全量双向权重)，按权重降序。"""
        out: list[tuple[str, float, DirectionalWeights]] = []
        for edge in self._edges.values():
            if node_id not in (edge.source_id, edge.target_id):
                continue
            other = edge.target_id if edge.source_id == node_id else edge.source_id
            kinds = [kind] if kind else list(edge.relations.keys())
            for k in kinds:
                pair = edge.relations.get(k)
                if pair is None:
                    continue
                oriented = self.get(node_id, other, k)
                w = oriented.ab if outgoing else oriented.ba
                if w >= min_weight:
                    out.append((other, w, oriented))
                    break
        out.sort(key=lambda item: item[1], reverse=True)
        return out

    def high_weight_tree(
        self,
        kind: str,
        threshold: float,
        roots: Iterable[str] | None = None,
        max_depth: int = 8,
    ) -> dict[str, list[dict]]:
        """导出"权重 >= threshold"的树状图（按权重降序，防环）。"""
        starts = list(roots) if roots is not None else [e.source_id for e in self._edges.values()]
        tree: dict[str, list[dict]] = {}
        visited: set[tuple[str, str]] = set()
        queue = [(r, 0) for r in starts]
        while queue:
            node, depth = queue.pop(0)
            if depth > max_depth:
                continue
            children = []
            for other, w, pair in self.neighbors(node, kind=kind, min_weight=threshold):
                if (node, other) in visited:
                    continue
                visited.add((node, other))
                children.append({"to": other, "weight": round(w, 3),
                                 "ba": round(pair.ba, 3), "depth": depth + 1})
                queue.append((other, depth + 1))
            if children:
                tree.setdefault(node, []).extend(children)
        return tree
