import json

from spatial_memory.entities import EntityType
from spatial_memory.events import ActionType
from spatial_memory.geometry import LocalTransform, Vec3
from spatial_memory.spaces import TopologyType
from spatial_memory.world import World
from spatial_memory import store


def _populated() -> World:
    world = World()
    world.add_space("tower", z_interval=[0, 3])
    world.add_space("L1", parent_id="tower", origin=Vec3(z=0), z_interval=[0, 3])
    world.add_space("atrium", parent_id="tower", origin=Vec3(x=8), z_interval=[0, 9],
                    topology_type=TopologyType.VOLUME)
    world.spawn("A", EntityType.CHARACTER, "L1", local=LocalTransform(origin=Vec3(x=1, z=1)),
                state={"hp": 100}, visibility=True)
    world.spawn("B", EntityType.CHARACTER, "L1", visibility=True)
    world.perform(ActionType.TALK, "A", target_id="B",
                  relations={"trust": {"ab": 9, "ba": 1}}, tick=1)
    return world


def test_save_and_load_roundtrip(tmp_path):
    world = _populated()
    path = store.save(world, tmp_path / "world.json")
    loaded = store.load(path)
    assert len(loaded.spaces) == 3
    assert len(loaded.entities) == 2
    assert len(loaded.events) == 1
    assert loaded.spaces.world_transform("atrium").origin.x == 8
    assert loaded.graph.get("A", "B", "trust").ab == 9
    assert loaded.graph.get("B", "A", "trust").ab == 1
    assert loaded.entities.get("A").state == {"hp": 100}


def test_events_jsonl_has_one_line_per_event(tmp_path):
    world = _populated()
    world.perform(ActionType.MOVE, "A", tick=2)
    path = store.save_events_jsonl(world, tmp_path / "events.jsonl")
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2
    assert lines[0]["action_type"] == "TALK"


def test_world_coordinates_are_not_persisted(tmp_path):
    world = _populated()
    path = store.save(world, tmp_path / "world.json")
    raw = path.read_text(encoding="utf-8")
    assert "world_point" not in raw
    data = json.loads(raw)
    for space in data["spaces"]:
        assert set(space["local_transform"]).issubset({"origin", "yaw"})
