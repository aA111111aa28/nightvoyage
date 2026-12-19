"""空间拓扑：支持规则楼层与跨层体积空间混合。

对齐架构师定义：
- id / parent_id / topology_type / local_transform / z_interval / passability
- z_interval 相对该空间自身原点，[z_min, z_max]；VOLUME 类（中庭、楼梯井、溶洞）
  允许跨多个楼层，LEVEL_GRID 视为 [0, 层高]。
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .geometry import EPS, LocalTransform, TransformCache, Vec3


class TopologyType(str, Enum):
    """空间拓扑类型。"""

    LEVEL_GRID = "LEVEL_GRID"      # 规则楼层网格
    VOLUME = "VOLUME"              # 不规则体积（中庭 / 楼梯井 / 溶洞）
    GRAPH_NODE = "GRAPH_NODE"      # 离散洞穴节点


class Space(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    parent_id: str | None = None
    topology_type: TopologyType = TopologyType.LEVEL_GRID
    local_transform: LocalTransform = LocalTransform()
    z_interval: list[float] = Field(default_factory=lambda: [0.0, 3.0])
    passability: dict = Field(default_factory=dict)

    @field_validator("z_interval")
    @classmethod
    def _check_interval(cls, v: list[float]) -> list[float]:
        if len(v) != 2:
            raise ValueError("z_interval 必须是 [z_min, z_max]")
        if v[0] >= v[1]:
            raise ValueError("z_interval 的 z_min 必须小于 z_max")
        return [float(v[0]), float(v[1])]

    @property
    def base_z(self) -> float:
        return self.local_transform.origin.z

    def world_z_range(self, base_z: float) -> list[float]:
        """世界 Z 区间 = 自身世界原点 Z（父链 compose 结果）+ 自身相对区间。"""
        return [base_z + self.z_interval[0], base_z + self.z_interval[1]]


class SpaceTree:
    """空间树：唯一持有父子关系，负责 compose 世界位姿与子树查询。"""

    def __init__(self) -> None:
        self._spaces: dict[str, Space] = {}
        self._children: dict[str, list[str]] = {}
        self.cache = TransformCache()

    # ---------- 结构变更 ----------
    def add(self, space: Space) -> Space:
        if space.id in self._spaces:
            raise ValueError(f"空间已存在: {space.id}")
        if space.parent_id is not None and space.parent_id not in self._spaces:
            raise ValueError(f"父空间不存在: {space.parent_id}")
        if space.parent_id == space.id:
            raise ValueError("空间不能以自己为父")
        self._spaces[space.id] = space
        self._children.setdefault(space.id, [])
        if space.parent_id is not None:
            self._children[space.parent_id].append(space.id)
        self.cache.invalidate()
        return space

    def get(self, space_id: str) -> Space:
        try:
            return self._spaces[space_id]
        except KeyError:
            raise KeyError(f"未知空间: {space_id}") from None

    def __contains__(self, space_id: object) -> bool:
        return space_id in self._spaces

    def __len__(self) -> int:
        return len(self._spaces)

    def all(self) -> list[Space]:
        return list(self._spaces.values())

    def children(self, space_id: str) -> list[Space]:
        return [self._spaces[c] for c in self._children.get(space_id, [])]

    def move_space(self, space_id: str, local_transform: LocalTransform) -> Space:
        """移动/改层高：只改局部变换，子树自动跟随；缓存整体失效。"""
        space = self.get(space_id)
        updated = space.model_copy(update={"local_transform": local_transform})
        self._spaces[space_id] = updated
        self.cache.invalidate()
        return updated

    # ---------- 世界位姿 ----------
    def world_transform(self, space_id: str) -> LocalTransform:
        cached = self.cache.get(space_id)
        if cached is not None:
            return cached
        chain: list[Space] = []
        cur = self.get(space_id)
        guard = 0
        while True:
            chain.append(cur)
            if cur.parent_id is None:
                break
            cur = self.get(cur.parent_id)
            guard += 1
            if guard > 256:
                raise RecursionError("空间层级过深，疑似环")
        pose = LocalTransform()
        for space in reversed(chain):
            pose = pose.then(space.local_transform)
        self.cache.put(space_id, pose)
        return pose

    def world_z_range(self, space_id: str) -> list[float]:
        space = self.get(space_id)
        pose = self.world_transform(space_id)
        return space.world_z_range(pose.origin.z)

    def world_point(self, space_id: str, local: Vec3) -> Vec3:
        return self.world_transform(space_id).then(
            LocalTransform(origin=local)
        ).origin

    # ---------- 查询 ----------
    def depth(self, space_id: str) -> int:
        d, cur = 0, self.get(space_id)
        while cur.parent_id is not None:
            d += 1
            cur = self.get(cur.parent_id)
        return d

    def subtree(self, root_id: str) -> list[str]:
        """含根自身的整棵子树（BFS）。"""
        out: list[str] = []
        queue = [root_id]
        while queue:
            sid = queue.pop(0)
            out.append(sid)
            queue.extend(self._children.get(sid, []))
        return out

    def ancestors(self, space_id: str, include_self: bool = False) -> list[str]:
        out: list[str] = [space_id] if include_self else []
        cur = self.get(space_id)
        while cur.parent_id is not None:
            out.append(cur.parent_id)
            cur = self.get(cur.parent_id)
        return out

    def is_ancestor(self, maybe_ancestor: str, space_id: str) -> bool:
        return maybe_ancestor in self.ancestors(space_id)
