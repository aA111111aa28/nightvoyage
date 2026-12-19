"""几何层：三维向量与局部变换。

架构师裁决 A 的落地约束：
- 世界坐标绝不落库，任何节点只保存相对父空间的 local_transform；
- 世界坐标一律沿父链 compose 得到；
- TransformCache 只是内存派生缓存，可随时丢弃重建，不参与持久化。
"""
from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict, field_validator

EPS = 1e-9


class Vec3(BaseModel):
    """三维向量，不可变。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def __add__(self, other: "Vec3") -> "Vec3":
        return Vec3(x=self.x + other.x, y=self.y + other.y, z=self.z + other.z)

    def __sub__(self, other: "Vec3") -> "Vec3":
        return Vec3(x=self.x - other.x, y=self.y - other.y, z=self.z - other.z)

    def scaled(self, k: float) -> "Vec3":
        return Vec3(x=self.x * k, y=self.y * k, z=self.z * k)

    def length(self) -> float:
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def rotate_z(self, yaw_deg: float) -> "Vec3":
        rad = math.radians(yaw_deg)
        c, s = math.cos(rad), math.sin(rad)
        return Vec3(x=self.x * c - self.y * s, y=self.x * s + self.y * c, z=self.z)


class LocalTransform(BaseModel):
    """相对父空间的局部变换：原点偏移 + 绕 Z 轴偏航角（角度制，逆时针为正）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    origin: Vec3 = Vec3()
    yaw: float = 0.0

    @field_validator("yaw")
    @classmethod
    def _wrap_yaw(cls, v: float) -> float:
        return (v + 180.0) % 360.0 - 180.0

    def then(self, child: "LocalTransform") -> "LocalTransform":
        """自己作为父，叠加子变换（先旋转子原点，再平移）。"""
        return LocalTransform(
            origin=self.origin + child.origin.rotate_z(self.yaw),
            yaw=self.yaw + child.yaw,
        )


#: 世界位姿与局部变换同构，用同一类型表达，避免两套运算。
WorldTransform = LocalTransform


def compose(parent: LocalTransform, child: LocalTransform) -> LocalTransform:
    return parent.then(child)


class TransformCache:
    """空间变换的内存缓存：key = space_id，value = 世界位姿。

    命中率可观测（stats），失效由空间树在结构变更时统一触发。
    """

    def __init__(self) -> None:
        self._data: dict[str, LocalTransform] = {}
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> LocalTransform | None:
        hit = self._data.get(key)
        if hit is None:
            self.misses += 1
        else:
            self.hits += 1
        return hit

    def put(self, key: str, value: LocalTransform) -> None:
        self._data[key] = value

    def invalidate(self, key: str | None = None) -> None:
        if key is None:
            self._data.clear()
        else:
            self._data.pop(key, None)

    def stats(self) -> dict[str, float]:
        total = self.hits + self.misses
        return {
            "hits": float(self.hits),
            "misses": float(self.misses),
            "hit_rate": (self.hits / total) if total else 0.0,
        }
