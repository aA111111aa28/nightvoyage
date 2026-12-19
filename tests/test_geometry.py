import math

import pytest

from spatial_memory.geometry import LocalTransform, TransformCache, Vec3, compose


def test_compose_applies_parent_yaw_to_child_origin():
    parent = LocalTransform(origin=Vec3(x=10, y=0, z=0), yaw=90)
    child = LocalTransform(origin=Vec3(x=5, y=0, z=0))
    world = compose(parent, child)
    assert world.origin.x == pytest.approx(10, abs=1e-9)
    assert world.origin.y == pytest.approx(5, abs=1e-9)
    assert world.yaw == pytest.approx(90)


def test_compose_accumulates_z_without_rotation():
    a = LocalTransform(origin=Vec3(z=3))
    b = LocalTransform(origin=Vec3(z=3))
    assert compose(a, b).origin.z == pytest.approx(6)


def test_yaw_is_wrapped_to_half_open_range():
    assert LocalTransform(yaw=370).yaw == pytest.approx(10)
    assert LocalTransform(yaw=-190).yaw == pytest.approx(170)


def test_rotate_z_matches_rotation_matrix():
    v = Vec3(x=1, y=0, z=0).rotate_z(90)
    assert v.x == pytest.approx(0, abs=1e-9)
    assert v.y == pytest.approx(1, abs=1e-9)


def test_transform_cache_counts_hits_and_misses():
    cache = TransformCache()
    assert cache.get("a") is None
    cache.put("a", LocalTransform(origin=Vec3(z=1)))
    assert cache.get("a") is not None
    stats = cache.stats()
    assert stats["hits"] == 1
    assert stats["misses"] == 1
    cache.invalidate("a")
    assert cache.get("a") is None
