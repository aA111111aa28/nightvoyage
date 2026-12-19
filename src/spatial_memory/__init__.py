"""spatial-memory：空间-记忆引擎（实体库 / 空间拓扑 / 事件溯源 / 双向权重 / 记忆树）。"""
from .config import CAUSE_DOWN_DEPTH, CAUSE_UP_DEPTH, HALF_LIFE_TICKS, WEIGHT_MAX
from .entities import Entity, EntityStore, EntityType, PassageError, check_passage
from .events import ActionType, Effect, Event, EventLog
from .geometry import LocalTransform, TransformCache, Vec3, WorldTransform, compose
from .graph import DirectionalWeights, Edge, RelationGraph, edge_key
from .memory import MemoryNode, MemoryTree
from .spaces import Space, SpaceTree, TopologyType
from .world import World

__all__ = [
    "ActionType", "CAUSE_DOWN_DEPTH", "CAUSE_UP_DEPTH", "DirectionalWeights",
    "Edge", "Effect", "Entity", "EntityStore", "EntityType", "Event", "EventLog",
    "HALF_LIFE_TICKS", "LocalTransform", "MemoryNode", "MemoryTree", "PassageError",
    "RelationGraph", "Space", "SpaceTree", "TopologyType", "TransformCache", "Vec3",
    "WEIGHT_MAX", "World", "WorldTransform", "check_passage", "compose", "edge_key",
]
