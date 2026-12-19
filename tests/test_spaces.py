import pytest

from spatial_memory.spaces import Space, SpaceTree, TopologyType
from spatial_memory.geometry import LocalTransform, Vec3


def _tower() -> SpaceTree:
    tree = SpaceTree()
    tree.add(Space(id="tower", z_interval=[0, 3]))
    tree.add(Space(id="L1", parent_id="tower", local_transform=LocalTransform(origin=Vec3(z=0)), z_interval=[0, 3]))
    tree.add(Space(id="L2", parent_id="tower", local_transform=LocalTransform(origin=Vec3(z=3)), z_interval=[0, 3]))
    tree.add(Space(id="L3", parent_id="tower", local_transform=LocalTransform(origin=Vec3(z=6)), z_interval=[0, 3]))
    tree.add(Space(
        id="atrium", parent_id="tower",
        local_transform=LocalTransform(origin=Vec3(x=8, z=0)),
        z_interval=[0, 9], topology_type=TopologyType.VOLUME,
    ))
    return tree


def test_child_requires_existing_parent():
    tree = SpaceTree()
    with pytest.raises(ValueError):
        tree.add(Space(id="orphan", parent_id="ghost"))


def test_duplicate_space_rejected():
    tree = _tower()
    with pytest.raises(ValueError):
        tree.add(Space(id="L1"))


def test_world_transform_composes_along_parent_chain():
    tree = _tower()
    assert tree.world_transform("L1").origin.z == pytest.approx(0)
    assert tree.world_transform("L2").origin.z == pytest.approx(3)
    assert tree.world_transform("L3").origin.z == pytest.approx(6)


def test_atrium_world_z_range_spans_three_floors():
    tree = _tower()
    assert tree.world_z_range("atrium") == pytest.approx([0, 9])
    assert tree.world_z_range("L3") == pytest.approx([6, 9])


def test_world_point_inside_atrium_uses_volume_interval():
    tree = _tower()
    point = tree.world_point("atrium", Vec3(x=0, y=0, z=7.5))
    assert point.z == pytest.approx(7.5)


def test_moving_floor_updates_subtree_and_invalidates_cache():
    tree = _tower()
    assert tree.world_transform("L3").origin.z == pytest.approx(6)
    before_hits = tree.cache.hits
    assert tree.world_transform("L3").origin.z == pytest.approx(6)  # 第二次命中缓存
    assert tree.cache.hits > before_hits
    tree.move_space("L3", LocalTransform(origin=Vec3(z=7), yaw=0))
    assert tree.world_transform("L3").origin.z == pytest.approx(7)
    assert tree.world_transform("L2").origin.z == pytest.approx(3)


def test_subtree_and_ancestors():
    tree = _tower()
    assert set(tree.subtree("tower")) == {"tower", "L1", "L2", "L3", "atrium"}
    assert tree.ancestors("atrium") == ["tower"]
    assert tree.is_ancestor("tower", "atrium")
    assert not tree.is_ancestor("L1", "atrium")


def test_z_interval_validation():
    with pytest.raises(ValueError):
        Space(id="bad", z_interval=[3, 1])
    with pytest.raises(ValueError):
        Space(id="bad2", z_interval=[1])
