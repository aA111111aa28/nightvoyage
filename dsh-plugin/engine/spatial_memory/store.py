"""持久化：事件流 JSONL（唯一真相）+ 其余聚合根 JSON 快照。

世界坐标不落库（裁决 A），所以这里只存 local_transform。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .entities import Entity, EntityStore
from .events import Event, EventLog
from .graph import DirectionalWeights, RelationGraph
from .memory import MemoryNode, MemoryTree
from .spaces import Space, TopologyType, SpaceTree
from .world import World


def save(world: World, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "tick": world.tick,
        "spaces": [s.model_dump(mode="json") for s in world.spaces.all()],
        "entities": [e.model_dump(mode="json") for e in world.entities.all()],
        "events": [e.model_dump(mode="json") for e in world.events.all()],
        "edges": [e.model_dump(mode="json") for e in world.graph.all()],
        "memory": [m.model_dump(mode="json") for m in world.memory.all()],
    }
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def save_events_jsonl(world: World, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as fh:
        for event in world.events.all():
            fh.write(json.dumps(event.model_dump(mode="json"), ensure_ascii=False) + "\n")
    return target


def load(path: str | Path) -> World:
    source = Path(path)
    data = json.loads(source.read_text(encoding="utf-8"))
    world = World()
    world.tick = int(data.get("tick", 0))
    for raw in data.get("spaces", []):
        world.spaces.add(Space.model_validate(raw))
    for raw in data.get("entities", []):
        world.entities.add(Entity.model_validate(raw))
    for raw in data.get("events", []):
        world.events.append(Event.model_validate(raw))
    for raw in data.get("edges", []):
        edge = world.graph.ensure(raw["source_id"], raw["target_id"], raw.get("created_tick", 0))
        for kind, pair in raw.get("relations", {}).items():
            edge.relations[kind] = DirectionalWeights(**pair)
        edge.updated_tick = raw.get("updated_tick", 0)
    for raw in data.get("memory", []):
        world.memory.add(MemoryNode.model_validate(raw))
    return world
