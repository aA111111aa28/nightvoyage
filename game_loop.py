"""Web 版业务闭环：场景搭建、回合处理、落库、上下文渲染。

把「玩家输入 → 引擎检索 → 大模型叙事 → 事件抽取 → 引擎写回」这条链路
从 Streamlit 里剥出来，做成可单测的纯逻辑，UI 只负责画。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from spatial_memory import (
    ActionType,
    EntityType,
    LocalTransform,
    TopologyType,
    Vec3,
    World,
)
from spatial_memory.config import CORE_STATE_FIELDS
from spatial_memory.persistence import SqliteStore

PLAYER_ID = "player"
DEFAULT_SPACE = "tavern"
DATA_DIR = Path("data")

ACTION_MAP = {
    "MOVE": ActionType.MOVE,
    "ATTACK": ActionType.ATTACK,
    "TALK": ActionType.TALK,
    "INTERACT": ActionType.INTERACT,
}


# --------------------------------------------------------------------------
# 场景
# --------------------------------------------------------------------------
def new_world() -> World:
    """一间酒馆：一层大堂 + 吧台区 + 后厨 + 二楼阁楼（跨层示例）。"""
    world = World()
    world.add_space("town", z_interval=[0, 12])
    world.add_space("tavern", parent_id="town", z_interval=[0, 3])
    world.add_space(
        "barzone", parent_id="tavern", z_interval=[0, 3], topology_type=TopologyType.VOLUME
    )
    world.add_space("backroom", parent_id="tavern", z_interval=[0, 3])
    world.add_space("attic", parent_id="tavern", origin=Vec3(x=4, y=0, z=3), z_interval=[3, 6])

    world.spawn(
        PLAYER_ID,
        EntityType.CHARACTER,
        DEFAULT_SPACE,
        local=LocalTransform(origin=Vec3(x=0, y=0, z=1.5)),
        attributes={"backpack": ["火把", "5 枚铜币", "妹妹的信"], "goal": "找到失踪的妹妹"},
        state={"hp": 100, "status": "alive", "position": "门口", "attitude": "alert"},
        visibility=True,
    )
    world.spawn(
        "bartender",
        EntityType.CHARACTER,
        "barzone",
        local=LocalTransform(origin=Vec3(x=2, y=1, z=1.5)),
        attributes={"role": "酒馆老板", "temper": "谨慎"},
        state={"hp": 40, "status": "alive", "position": "吧台后", "attitude": "wary"},
        visibility=True,
    )
    world.spawn(
        "drunkard",
        EntityType.CHARACTER,
        "barzone",
        local=LocalTransform(origin=Vec3(x=3, y=2, z=1.5)),
        state={"hp": 30, "status": "alive", "position": "角落", "attitude": "drunk"},
        visibility=True,
    )
    world.spawn(
        "old_sword",
        EntityType.ITEM,
        "backroom",
        local=LocalTransform(origin=Vec3(x=1, y=1, z=0.5)),
        attributes={"material": "铁", "condition": "生锈"},
        state={"position": "后厨木架"},
        visibility=False,
    )

    first = world.perform(
        ActionType.TALK,
        PLAYER_ID,
        target_id="bartender",
        payload={"note": "开场：玩家向老板打听妹妹的下落"},
        relations={"familiarity": {"ab": 2, "ba": 1}},
        tick=1,
    )
    world.remember(
        "m-seed-1",
        owner_id="bartender",
        subject_id=PLAYER_ID,
        space_id="barzone",
        event_id=first.event_id,
        summary="外来客打听一个失踪的姑娘，神色不像在说谎",
        importance=0.7,
    )
    world.remember(
        "m-seed-2",
        owner_id=PLAYER_ID,
        subject_id="tavern",
        space_id="tavern",
        event_id=first.event_id,
        summary="酒馆老板说话吞吞吐吐，似乎在隐瞒什么",
        importance=0.8,
    )
    world.remember(
        "m-seed-3",
        owner_id=PLAYER_ID,
        subject_id="bartender",
        space_id="barzone",
        summary="老板右手一直按在吧台下面，可能藏着家伙",
        importance=0.5,
    )
    world.tick = 1
    return world


# --------------------------------------------------------------------------
# 持久化
# --------------------------------------------------------------------------
DEFAULT_SAVE = "默认战役"


def safe_save_name(name: str | None) -> str:
    """战役名既能当目录名又不丢信息：去掉路径分隔符与 Windows 非法字符。"""
    clean = re.sub(r'[\\/:*?"<>|\s]+', "_", (name or "").strip())
    clean = clean.strip("._")
    return clean[:40] or DEFAULT_SAVE


def save_dir(data_dir: Path | str = DATA_DIR, save_name: str | None = None) -> Path:
    return Path(data_dir) / "saves" / safe_save_name(save_name)


def list_saves(data_dir: Path | str = DATA_DIR) -> list[str]:
    """列出已有战役（以存在 world.db 为准），按名称排序。"""
    root = Path(data_dir) / "saves"
    if not root.exists():
        return []
    names = [p.name for p in root.iterdir() if (p / "world.db").exists()]
    return sorted(names)


def create_save(data_dir: Path | str = DATA_DIR, save_name: str | None = None) -> str:
    name = safe_save_name(save_name)
    qdir = save_dir(data_dir, name)
    qdir.mkdir(parents=True, exist_ok=True)
    return name


def paths(
    data_dir: Path | str = DATA_DIR, save_name: str | None = None
) -> tuple[Path, Path]:
    base = save_dir(data_dir, save_name)
    base.mkdir(parents=True, exist_ok=True)
    return base / "world.db", base / "events.jsonl"


def memories_path(data_dir: Path | str = DATA_DIR, save_name: str | None = None) -> Path:
    """第二本真源：记忆流水（只追加）。SQLite 掉了也能靠它 + 事件流重建。"""
    return save_dir(data_dir, save_name) / "memories.jsonl"


def save_world(
    world: World, data_dir: Path | str = DATA_DIR, save_name: str | None = None
) -> dict[str, int]:
    db_path, events_path = paths(data_dir, save_name)
    store = SqliteStore(db_path, events_path, memories_path(data_dir, save_name))
    try:
        return store.save_world(world)
    finally:
        store.close()


def load_world(
    data_dir: Path | str = DATA_DIR, save_name: str | None = None
) -> World | None:
    db_path, events_path = paths(data_dir, save_name)
    if not db_path.exists():
        return None
    store = SqliteStore(db_path, events_path)
    try:
        return store.load_world()
    finally:
        store.close()


def rebuild_from_jsonl(
    data_dir: Path | str = DATA_DIR, save_name: str | None = None
) -> dict[str, Any]:
    """SQLite 损坏/被删时，用两本 JSONL 全量重放重建世界，并重写 SQLite。

    只在「检测到索引损坏」或「用户点重建按钮」时调用——不做每次启动全量重放，
    否则启动会随事件量线性变慢。返回统计供 UI 展示，异常收敛成 {"error": ...}。
    """
    base = save_dir(data_dir, save_name)
    db_path = base / "world.db"
    events_path = base / "events.jsonl"
    journal = base / "memories.jsonl"
    if not events_path.exists():
        return {"error": "没有事件流水可重放（events.jsonl 不存在）", "events": 0, "memories": 0}
    try:
        world = new_world()  # 静态骨架：空间拓扑 + 实体基础属性（不进事件流）
        world.events.clear()  # 清掉种子事件，改由流水重放
        world.memory.clear()  # 清掉种子记忆，改由记忆流水重放
        stats = SqliteStore.replay_jsonl(world, events_path, journal if journal.exists() else None)
        # 重建完成后写回 SQLite（此时不再追加 JSONL，避免重复行）
        store = SqliteStore(db_path)
        try:
            store.save_world(world)
        finally:
            store.close()
        stats["db"] = str(db_path)
        stats["ok"] = True
        return stats
    except Exception as exc:  # noqa: BLE001 - 重建失败也只回报，不炸 UI
        return {"error": str(exc), "events": 0, "memories": 0}


def load_or_new(
    data_dir: Path | str = DATA_DIR, save_name: str | None = None
) -> tuple[World, bool]:
    """优先读存档；**索引损坏时先尝试从 JSONL 自愈**；仍失败才回退新场景。"""
    try:
        world = load_world(data_dir, save_name)
        if world is not None and PLAYER_ID in world.entities:
            return world, True
    except Exception:  # noqa: BLE001 - 存档损坏不应阻断开局
        pass
    # 自愈通道：SQLite 坏了但事件流水还在 → 全量重放重建
    try:
        if (save_dir(data_dir, save_name) / "events.jsonl").exists():
            stats = rebuild_from_jsonl(data_dir, save_name)
            if stats.get("ok"):
                world = load_world(data_dir, save_name)
                if world is not None and PLAYER_ID in world.entities:
                    return world, True
    except Exception:  # noqa: BLE001 - 自愈失败同样不阻断
        pass
    return new_world(), False


# --------------------------------------------------------------------------
# 上下文与提示词
# --------------------------------------------------------------------------
def format_context(rows: list[dict[str, Any]]) -> str:
    """把检索结果压成给大模型看的短上下文（带权重与因果深度标注）。"""
    if not rows:
        return "- （暂无相关记忆，按常理推进）"
    lines: list[str] = []
    for row in rows[:12]:
        node = row["memory"]
        weight = row.get("relation_weight", 0.0)
        depth = row.get("cause_depth", 0)
        tag = "[" + node.owner_id + "→" + (node.subject_id or node.owner_id)
        tag += " 权重%.1f" % weight
        if depth:
            tag += " 因果%d" % depth
        tag += "]"
        lines.append("- " + tag + " " + node.summary)
    return "\n".join(lines)


def build_prompt(player_input: str, world: World, rows: list[dict[str, Any]]) -> str:
    player = world.entities.get(PLAYER_ID)
    the_space = player.space_id
    try:
        nearby = [
            e.id for e in world.entities.in_subtree(the_space) if e.id != PLAYER_ID
        ][:6]
    except Exception:  # noqa: BLE001
        nearby = []
    return (
        "玩家当前位于【" + the_space + "】，附近有：" + (", ".join(nearby) or "无") + "。\n"
        "上下文记忆：\n" + format_context(rows) + "\n\n"
        "玩家动作：" + player_input
    )


def retrieve_context(
    world: World, min_weight: float = 0.0, limit: int = 12
) -> list[dict[str, Any]]:
    player = world.entities.get(PLAYER_ID)
    try:
        return world.retrieve(
            subject_id=player.id,
            space_id=player.space_id,
            min_weight=min_weight,
            limit=limit,
        )
    except Exception:  # noqa: BLE001 - 检索异常降级为"无记忆"，不阻断对话
        return []


# --------------------------------------------------------------------------
# 写回事件与记忆
# --------------------------------------------------------------------------
def _sanitize_changes(changes: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(changes, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for entity_id, patch in changes.items():
        if not isinstance(patch, dict):
            continue
        core = {k: v for k, v in patch.items() if k in CORE_STATE_FIELDS}
        if core:
            out[str(entity_id)] = core
    return out


def _local_for_space(world: World, space_id: str, current: LocalTransform) -> LocalTransform:
    """跨层移动时把局部 Z 夹进目标空间的 z_interval，避免引擎的通行校验拒绝。"""
    try:
        z_min, z_max = world.spaces.get(space_id).z_interval
    except (KeyError, ValueError, TypeError):
        return current
    margin = 0.5 if (z_max - z_min) > 1.0 else 0.0
    z = min(max(current.origin.z, z_min + margin), z_max - margin)
    return LocalTransform(origin=Vec3(x=current.origin.x, y=current.origin.y, z=z), yaw=current.yaw)


def apply_extraction(
    world: World, data: dict[str, Any], fallback_space: str = DEFAULT_SPACE
) -> dict[str, Any]:
    """把记录员抽出的 JSON 增量写进引擎；任何单条失败都跳过并记入 skipped。"""
    applied: dict[str, Any] = {"events": [], "memories": [], "skipped": []}

    for raw in data.get("events") or []:
        if not isinstance(raw, dict):
            applied["skipped"].append("非字典事件")
            continue
        action_name = str(raw.get("action_type", "")).upper()
        action = ACTION_MAP.get(action_name)
        if action is None:
            applied["skipped"].append("未知动作类型 " + action_name)
            continue
        actor = raw.get("actor_id") or PLAYER_ID
        if actor not in world.entities:
            actor = PLAYER_ID
        target = raw.get("target_id")
        if target and target not in world.entities:
            target = None
        try:
            world.tick += 1
            if action is ActionType.MOVE:
                move_to = raw.get("move_to") or fallback_space
                if move_to not in world.spaces:
                    move_to = fallback_space
                local = _local_for_space(
                    world, move_to, world.entities.get(actor).local_transform
                )
                event = world.perform_move(actor, move_to, local)
            else:
                relations = raw.get("relations")
                event = world.perform(
                    action,
                    actor,
                    target_id=target,
                    changes=_sanitize_changes(raw.get("changes")),
                    relations=relations if isinstance(relations, dict) else None,
                    payload={"summary": raw.get("summary", ""), **(raw.get("payload") or {})},
                )
            applied["events"].append(event.event_id)
            summary = str(raw.get("summary") or "").strip()
            if summary:
                node_id = "m-" + event.event_id
                owner_space = world.entities.get(actor).space_id
                world.remember(
                    node_id,
                    owner_id=actor,
                    subject_id=target or actor,
                    space_id=owner_space,
                    event_id=event.event_id,
                    summary=summary[:120],
                    importance=0.7 if action is ActionType.ATTACK else 0.4,
                )
                applied["memories"].append(node_id)
        except Exception as exc:  # noqa: BLE001 - 单条坏数据不该打断整回合
            applied["skipped"].append(action_name + ": " + str(exc))

    for idx, raw in enumerate(data.get("memories") or []):
        if not isinstance(raw, dict):
            continue
        owner = raw.get("owner_id") or PLAYER_ID
        if owner not in world.entities:
            owner = PLAYER_ID
        summary = str(raw.get("summary") or "").strip()
        if not summary:
            continue
        node_id = "m-%05d-%d" % (world.tick, idx)
        if node_id in world.memory:
            continue
        try:
            world.remember(
                node_id,
                owner_id=owner,
                subject_id=raw.get("subject_id"),
                space_id=world.entities.get(owner).space_id,
                summary=summary[:120],
                importance=float(raw.get("importance", 0.5) or 0.5),
            )
            applied["memories"].append(node_id)
        except Exception as exc:  # noqa: BLE001
            applied["skipped"].append("memory: " + str(exc))
    return applied


# --------------------------------------------------------------------------
# 一回合
# --------------------------------------------------------------------------
def finish_turn(
    world: World,
    connector,
    player_input: str,
    narrative: str,
    history_text: str = "",
    data_dir: Path | str = DATA_DIR,
    save_name: str | None = None,
    persist: bool = True,
    result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """叙事已经产出（含流式）之后的收尾：抽取事件 → 写回引擎 → 落库。"""
    out: dict[str, Any] = dict(result or {})
    out["narrative"] = narrative
    out.setdefault("rows", [])
    out.setdefault("stats", {})
    out.setdefault("applied", {})
    out.setdefault("error", "")
    out.setdefault("saved", {})
    try:
        chat = history_text + "\n玩家：" + player_input + "\nDM：" + narrative
        data: dict[str, Any] = {"events": [], "memories": []}
        try:
            data = connector.extract_events(chat)
        except Exception as exc:  # noqa: BLE001 - 抽取失败不阻断存档
            out["error"] = (out["error"] + " 事件抽取失败：" + str(exc)).strip()
        out["applied"] = apply_extraction(world, data or {})
        if persist:
            try:
                out["saved"] = save_world(world, data_dir, save_name)
            except Exception as exc:  # noqa: BLE001 - 存档失败只提示
                out["error"] = (out["error"] + " 存档失败：" + str(exc)).strip()
    except Exception as exc:  # noqa: BLE001 - 兜底，UI 永不崩
        out["error"] = (out["error"] + " 回合收尾异常：" + str(exc)).strip()
    return out


def export_graphviz(world: World) -> str:
    """导出实体关系图 DOT 文本（调试可视化用，不依赖 graphviz 库）。"""
    lines = ["digraph memory_graph {", "  rankdir=LR;", "  node [shape=box, fontname=\"Consolas\"];"]
    nodes: dict[str, str] = {}
    for entity in world.entities.all():
        hp = entity.state.get("hp")
        label = entity.id
        if hp is not None:
            label += "\\nhp=" + str(hp)
        nodes[entity.id] = label
    for edge in world.graph.all():
        for endpoint in (edge.source_id, edge.target_id):
            nodes.setdefault(endpoint, endpoint)
    for node_id, label in sorted(nodes.items()):
        lines.append('  "%s" [label="%s"];' % (node_id, label))
    for edge in world.graph.all():
        for kind, weights in edge.relations.items():
            lines.append(
                '  "%s" -> "%s" [label="%s ab=%.1f ba=%.1f"];'
                % (edge.source_id, edge.target_id, kind, weights.ab, weights.ba)
            )
    lines.append("}")
    return "\n".join(lines)


def process_turn(
    connector,
    world: World,
    player_input: str,
    history_text: str = "",
    data_dir: Path | str = DATA_DIR,
    save_name: str | None = None,
    persist: bool = True,
) -> dict[str, Any]:
    """执行一个完整回合，返回 UI 需要的一切（异常也收敛成字典）。"""
    result: dict[str, Any] = {
        "narrative": "",
        "rows": [],
        "stats": {},
        "applied": {},
        "error": "",
        "saved": {},
    }
    try:
        rows = retrieve_context(world)
        result["rows"] = rows
        result["stats"] = dict(world.memory.last_stats)
        prompt = build_prompt(player_input, world, rows)
        context = format_context(rows)
        try:
            result["narrative"] = connector.generate_narrative(prompt, context)
        except Exception as exc:  # noqa: BLE001 - 叙事失败降级
            result["error"] = "叙事生成失败：" + str(exc)
            result["narrative"] = "（DM 这边卡了一下，但这回合仍会被记录。）"

        result = finish_turn(
            world,
            connector,
            player_input,
            result["narrative"],
            history_text=history_text,
            data_dir=data_dir,
            save_name=save_name,
            persist=persist,
            result=result,
        )
    except Exception as exc:  # noqa: BLE001 - 兜底，UI 永不崩
        result["error"] = "回合处理异常：" + str(exc)
    return result


# --------------------------------------------------------------------------
# 给 UI 读的展示数据
# --------------------------------------------------------------------------
def player_view(world: World) -> dict[str, Any]:
    try:
        player = world.entities.get(PLAYER_ID)
        space_id = player.space_id
        try:
            the_space = world.spaces.get(space_id)
            world_pos = world.spaces.world_point(space_id, player.local_transform.origin)
            place = the_space.id + "（" + the_space.topology_type.value + "）"
        except KeyError:
            world_pos, place = Vec3(), space_id
        backpack = player.attributes.get("backpack", [])
        origin = player.local_transform.origin
        return {
            "place": place,
            "coords": "(%.1f, %.1f, %.1f)" % (world_pos.x, world_pos.y, world_pos.z),
            "local": "(%.1f, %.1f, %.1f)" % (origin.x, origin.y, origin.z),
            "hp": player.state.get("hp", "-"),
            "status": player.state.get("status", "-"),
            "backpack": backpack if isinstance(backpack, list) else [str(backpack)],
            "goal": player.attributes.get("goal", ""),
        }
    except Exception:  # noqa: BLE001
        return {
            "place": "-",
            "coords": "-",
            "local": "-",
            "hp": "-",
            "status": "-",
            "backpack": [],
            "goal": "",
        }


def world_view(world: World) -> dict[str, Any]:
    try:
        return {
            "spaces": len(world.spaces),
            "entities": len(world.entities),
            "events": len(world.events),
            "memories": len(world.memory),
            "tick": world.tick,
            "relations": len(world.graph),
        }
    except Exception:  # noqa: BLE001
        return {
            "spaces": 0,
            "entities": 0,
            "events": 0,
            "memories": 0,
            "tick": 0,
            "relations": 0,
        }


def memory_lines(rows: list[dict[str, Any]]) -> list[str]:
    """左侧"记忆树状图"用的 Markdown 行。"""
    if not rows:
        return ["_（本回合没有命中记忆）_"]
    out: list[str] = []
    for row in rows:
        node = row["memory"]
        weight = row.get("relation_weight", 0.0)
        depth = row.get("cause_depth", 0)
        bar = "●" * max(1, min(5, int(weight / 2) + 1))
        line = "- " + bar + " **" + node.owner_id + "** 权重 %.1f" % weight
        if depth:
            line += " · 因果 %d" % depth
        line += "\n  " + node.summary
        out.append(line)
    return out


def state_to_json(world: World) -> str:
    """调试用：当前实体状态快照。"""
    return json.dumps(
        {e.id: e.state for e in world.entities.all()}, ensure_ascii=False, indent=2
    )
