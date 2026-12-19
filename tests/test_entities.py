import pytest

from spatial_memory.entities import Entity, EntityStore, EntityType, PassageError
from spatial_memory.geometry import LocalTransform, Vec3
from spatial_memory.spaces import Space, SpaceTree, TopologyType
from spatial_memory.world import World


def _world() -> World:
    world = World()
    world.add_space("hall", z_interval=[0, 3])
    world.add_space("crawl", z_interval=[0, 1.2],
                    passability={"size_limit": "small", "requires": "climb"})
    return world


def test_spawn_validates_z_interval():
    world = _world()
    with pytest.raises(PassageError):
        world.spawn("p1", EntityType.CHARACTER, "hall",
                    local=LocalTransform(origin=Vec3(z=5)))


def test_passability_size_limit_blocks_large_entity():
    world = _world()
    with pytest.raises(PassageError):
        world.spawn("big", EntityType.CHARACTER, "crawl",
                    local=LocalTransform(origin=Vec3(z=0.5)),
                    attributes={"size": "large", "capabilities": ["climb"]})


def test_passability_requires_capability():
    world = _world()
    with pytest.raises(PassageError):
        world.spawn("no-climb", EntityType.CHARACTER, "crawl",
                    local=LocalTransform(origin=Vec3(z=0.5)),
                    attributes={"size": "small"})
    ok = world.spawn("climber", EntityType.CHARACTER, "crawl",
                     local=LocalTransform(origin=Vec3(z=0.5)),
                     attributes={"size": "small", "capabilities": ["climb"]})
    assert ok.space_id == "crawl"


def test_move_updates_local_only_and_world_position_follows():
    world = _world()
    world.spawn("hero", EntityType.CHARACTER, "hall", local=LocalTransform(origin=Vec3(x=2, z=1)))
    assert world.entities.world_position("hero").x == pytest.approx(2)
    world.entities.move("hero", "hall", LocalTransform(origin=Vec3(x=4, z=1)))
    assert world.entities.world_position("hero").x == pytest.approx(4)
    assert world.entities.get("hero").space_id == "hall"


def test_visibility_defaults_to_hidden():
    world = _world()
    entity = world.spawn("door", EntityType.ITEM, "hall")
    assert entity.visibility is False
    assert world.entities.reveal("door").visibility is True


def test_state_and_attributes_are_separate():
    world = _world()
    world.spawn("rat", EntityType.CHARACTER, "hall", state={"hp": 5}, attributes={"size": "small"})
    world.entities.set_state("rat", {"hp": 3})
    rat = world.entities.get("rat")
    assert rat.state == {"hp": 3}
    assert rat.attributes == {"size": "small"}
