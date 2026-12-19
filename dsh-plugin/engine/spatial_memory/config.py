"""全局常量：全部可配，字段名与架构师裁决一一对应。"""
from __future__ import annotations

from typing import Final

# 权重上下界：架构师示例用 0-10 量纲（"A 对 B 是 10，B 对 A 是 3"）。
WEIGHT_MAX: Final[float] = 10.0
WEIGHT_MIN: Final[float] = 0.0

# 裁决 5：时间衰减半衰期默认 30，按游戏内 tick 计，不按现实时间。
HALF_LIFE_TICKS: Final[float] = 30.0

# 裁决 4：因果链剪枝深度，向上（前因）2 层，向下（后果）1 层。
CAUSE_UP_DEPTH: Final[int] = 2
CAUSE_DOWN_DEPTH: Final[int] = 1

# 衰减低于该值即视为失去检索意义（不删除，仍保留审计链）。
DECAY_FLOOR: Final[float] = 1e-6

# 架构师第二轮裁决 3：effect.before/after 只存核心状态字段，防止存储膨胀。
# 需要扩展时改这里，不要往事件里塞整份实体字典。
CORE_STATE_FIELDS: Final[tuple[str, ...]] = ("hp", "status", "position", "alive", "attitude")

# 权重增量语义（裁决 Q1）：事件里给数字 = 增量 δ（0-10 量纲换算成比例），
# 给 {"set": n} = 绝对覆盖。δ 用饱和公式 w' = w + δ/10 * (W_MAX - w) 防爆表。
DELTA_NORMALIZE: Final[bool] = True

# token 估算：中文为主，粗略按 2 字符/token 折算，仅用于「上下文精简率」统计。
CHARS_PER_TOKEN: Final[float] = 2.0
