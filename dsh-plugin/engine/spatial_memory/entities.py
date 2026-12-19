"""实体库：角色 / 物品 / 建筑。

对齐架构师定义：
- id / entity_type / attributes / state / space_id / local_transform / visibility
- 不存绝对坐标；state 与 attributes 分离（状态机 vs 基础参数）。
"""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .config import CORE_STATE_FIELDS
from .geometry import EPS, LocalTransform, Vec3
from .spaces import Space, SpaceTree

SIZE_ORDER = {"small": 0, "medium": 1, "large": 2}


class EntityType(str, Enum):
    CHARACTER = "CHARACTER"
    ITEM = "ITEM"
    BUILDING = "BUILDING"


class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    entity_type: EntityType = EntityType.ITEM
    attributes: dict[str, Any] = Field(default_factory=dict)
    state: dict[str, Any] = Field(default_factory=dict)
    space_id: str
    local_transform: LocalTransform = LocalTransform()
    visibility: bool = False  # 迷雾机制：是否已向玩家揭示

    def snapshot(self) -> dict[str, Any]:
        """完整状态快照（存档/回放重建用）。"""
        return dict(self.state)

    def core_snapshot(self) -> dict[str, Any]:
        """核心状态快照：只有 CORE_STATE_FIELDS 里的键，写进事件 effect 的就是这个。"""
        return {k: self.state[k] for k in CORE_STATE_FIELDS if k in self.state}


class PassageError(ValueError):
    """通行校验失败：空间 z 区间不含该点，或 passability 不满足。"""


def check_passage(space: Space, entity: Entity, local: LocalTransform) -> None:
    """进入空间校验：Z 区间 + 通行限制。

    passability 约定（与架构师示例一致）:
        {"size_limit": "medium"}          体型上限
        {"requires": "climb"}             需要的能力/装备
    """
    z = local.origin.z
    lo, hi = space.z_interval
    if z < lo - EPS or z > hi + EPS:
        raise PassageError(
            f"实体的局部 Z {z:.3f} 不在空间 {space.id} 的 z_interval [{lo}, {hi}] 内"
        )
    limit = space.passability.get("size_limit")
    if limit is not None:
        size = str(entity.attributes.get("size", "medium"))
        if SIZE_ORDER.get(size, 1) > SIZE_ORDER.get(limit, 1):
            raise PassageError(
                f"实体 {entity.id} 体型 {size} 超过空间 {space.id} 的限制 {limit}"
            )
    required = space.passability.get("requires")
    if required is not None:
        caps = set(entity.attributes.get("capabilities", []) or [])
        if required not in caps:
            raise PassageError(f"实体 {entity.id} 缺少通过空间 {space.id} 所需能力 {required}")


class EntityStore:
    def __init__(self, spaces: SpaceTree) -> None:
        self.spaces = spaces
        self._entities: dict[str, Entity] = {}

    def __contains__(self, entity_id: object) -> bool:
        return entity_id in self._entities

    def __len__(self) -> int:
        return len(self._entities)

    def all(self) -> list[Entity]:
        return list(self._entities.values())

    def get(self, entity_id: str) -> Entity:
        try:
            return self._entities[entity_id]
        except KeyError:
            raise KeyError(f"未知实体: {entity_id}") from None

    def add(self, entity: Entity) -> Entity:
        if entity.id in self._entities:
            raise ValueError(f"实体已存在: {entity.id}")
        space = self.spaces.get(entity.space_id)
        check_passage(space, entity, entity.local_transform)
        self._entities[entity.id] = entity
        return entity

    def move(self, entity_id: str, space_id: str, local: LocalTransform | None = None) -> Entity:
        entity = self.get(entity_id)
        target_space = self.spaces.get(space_id)
        new_local = local if local is not None else entity.local_transform
        check_passage(target_space, entity, new_local)
        updated = entity.model_copy(update={"space_id": space_id, "local_transform": new_local})
        self._entities[entity_id] = updated
        return updated

    def set_state(self, entity_id: str, state: dict[str, Any]) -> Entity:
        """整体替换状态（存档恢复用）。"""
        entity = self.get(entity_id)
        updated = entity.model_copy(update={"state": dict(state)})
        self._entities[entity_id] = updated
        return updated

    def patch_state(self, entity_id: str, patch: dict[str, Any]) -> Entity:
        """合并式补丁：事件 effects 回放走这条，不覆盖未涉及的字段。"""
        entity = self.get(entity_id)
        updated = entity.model_copy(update={"state": {**entity.state, **patch}})
        self._entities[entity_id] = updated
        return updated

    def set_attributes(self, entity_id: str, attributes: dict[str, Any]) -> Entity:
        entity = self.get(entity_id)
        merged = {**entity.attributes, **attributes}
        updated = entity.model_copy(update={"attributes": merged})
        self._entities[entity_id] = updated
        return updated

    def reveal(self, entity_id: str, revealed: bool = True) -> Entity:
        entity = self.get(entity_id)
        updated = entity.model_copy(update={"visibility": revealed})
        self._entities[entity_id] = updated
        return updated

    def in_space(self, space_id: str) -> list[Entity]:
        return [e for e in self._entities.values() if e.space_id == space_id]

    def in_subtree(self, root_id: str) -> list[Entity]:
        ids = set(self.spaces.subtree(root_id))
        return [e for e in self._entities.values() if e.space_id in ids]

    def world_position(self, entity_id: str) -> Vec3:
        entity = self.get(entity_id)
        return self.spaces.world_point(entity.space_id, entity.local_transform.origin)
