"""夜航 · 世界书：对话与独立存档（v2.0）。

一场对话 = 主世界书 +（可选）DLC 世界书 + 剧本 +（可选）DLC 剧本 + 出场人物 + 叙述视角。
每场对话在 data/conversations/<conv-id>/ 下有独立的事件、记忆、场景流水，
同名世界书可以开任意多场互不干扰的对话。
"""
from __future__ import annotations

import copy
import json
import re
import time
import uuid
from pathlib import Path
from typing import Any

import script_store as ss
import world_core as wc
import world_map as wm

VERSION = 2

# 对话引擎持有 SQLite 连接；Windows 下不先关闭，删除目录会撞上 world.db 占用。
# 用强引用列表：engine_for 可能被多次调用（Streamlit 重跑、测试断言），弱引用会让
# 临时引擎在注册表里消失，关闭时漏掉它留下的连接。
_ENGINE_REGISTRY: dict[str, list["wc.WorldEngine"]] = {}


def _register_engine(cid: str, engine: "wc.WorldEngine") -> None:
    bucket = _ENGINE_REGISTRY.setdefault(str(cid), [])
    if not any(x is engine for x in bucket):
        bucket.append(engine)


def close_engines(cid: str) -> None:
    bucket = _ENGINE_REGISTRY.pop(str(cid), None)
    if not bucket:
        return
    for engine in bucket:
        try:
            engine.close()
        except Exception:  # noqa: BLE001 - 清理阶段的异常不能挡住删除
            pass


# ---------------------------------------------------------------------------
# 路径 / 读写
# ---------------------------------------------------------------------------
def conversations_root(root: Path | str | None = None) -> Path:
    return (Path(root) / "conversations") if root else (wc.DATA_ROOT / "data" / "conversations")


def conversation_dir(cid: str, root: Path | str | None = None) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "", str(cid or ""))[:64]
    if not safe:
        raise ValueError("对话 id 不合法。")
    return conversations_root(root) / safe


def load_conversation(cid: str, root: Path | str | None = None) -> dict[str, Any] | None:
    path = conversation_dir(cid, root) / "conversation.json"
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(raw, dict) or raw.get("version") != VERSION or not raw.get("id"):
        return None
    return raw


def save_conversation(record: dict[str, Any], root: Path | str | None = None) -> dict[str, Any]:
    cid = str(record.get("id") or "")
    directory = conversation_dir(cid, root)
    directory.mkdir(parents=True, exist_ok=True)
    record["version"] = VERSION
    record["updated_at"] = time.strftime("%Y-%m-%d %H:%M")
    path = directory / "conversation.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return record


def list_conversations(root: Path | str | None = None) -> list[dict[str, Any]]:
    base = conversations_root(root)
    if not base.exists():
        return []
    out: list[dict[str, Any]] = []
    for path in base.glob("*/conversation.json"):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(raw, dict) or raw.get("version") != VERSION or not raw.get("id"):
            continue
        raw["turns"] = _turn_count(Path(path).parent)
        out.append(raw)
    out.sort(key=lambda x: str(x.get("updated_at") or ""), reverse=True)
    return out


def delete_conversation(cid: str, root: Path | str | None = None) -> bool:
    directory = conversation_dir(cid, root)
    if not directory.exists():
        return False
    # 先把这个对话的引擎（含 SQLite 连接）关掉，再删目录；否则 Windows 会留下 -wal/-shm。
    close_engines(cid)
    import shutil
    shutil.rmtree(directory, ignore_errors=True)
    return not directory.exists()


def _turn_count(directory: Path) -> int:
    path = directory / "scene.jsonl"
    if not path.exists():
        return 0
    count = 0
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict) and row.get("role") == "user":
                count += 1
    except OSError:
        return 0
    return count


def _read_scene(directory: Path) -> list[dict[str, Any]]:
    path = directory / "scene.jsonl"
    if not path.exists():
        return []
    rows = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    except OSError:
        return []
    return rows


def touch(cid: str, *, loc_id: str = "", root: Path | str | None = None) -> dict[str, Any] | None:
    record = load_conversation(cid, root)
    if record is None:
        return None
    if loc_id:
        record["loc_id"] = loc_id
    return save_conversation(record, root)


# ---------------------------------------------------------------------------
# 组合世界：主书 + DLC 增量补丁
# ---------------------------------------------------------------------------
def dlc_worlds_for(main_id: str) -> list[dict[str, Any]]:
    return [w for w in wc.WORLDS if w.get("dlc_parent") == main_id and w.get("id") != main_id]


def _merge_text_lists(base: list[Any], extra: list[Any]) -> list[Any]:
    out = list(base)
    seen = {str(x) for x in out}
    for item in extra:
        text = str(item)
        if text and text not in seen:
            seen.add(text)
            out.append(item)
    return out


def compose_world_meta(main_id: str, dlc_ids: list[str] | None = None) -> dict[str, Any]:
    """把主世界书与选中的 DLC 增量补丁合成一份运行态 meta。

    主书优先：同名地点/规则/传说/NPC/图层节点一律保留主书版本；DLC 只追加新内容。
    """
    if main_id not in wc.WORLD_INDEX:
        raise KeyError("unknown world: " + main_id)
    base = copy.deepcopy(wc.WORLD_INDEX[main_id])
    base.setdefault("worldbook", {})
    base["worldbook"].setdefault("locations", [])
    base["worldbook"].setdefault("lore", [])
    base["worldbook"].setdefault("rules", [])
    base["dlc_worlds"] = []
    base["dlc_names"] = []
    dlc_metas: list[dict[str, Any]] = []
    chosen: list[str] = []
    for did in dlc_ids or []:
        did = str(did)
        if did == main_id or did in chosen:
            continue
        meta = wc.WORLD_INDEX.get(did)
        if not isinstance(meta, dict):
            raise ValueError("DLC 世界书不存在：" + did)
        if meta.get("dlc_parent") != main_id:
            raise ValueError("《" + str(meta.get("name")) + "》不是《" + str(base.get("name")) + "》的 DLC。")
        chosen.append(did)
        dlc_metas.append(copy.deepcopy(meta))

    seen_names = {str(x.get("name", "")).casefold() for x in base.get("locations") or [] if isinstance(x, dict)}
    seen_ids = {str(x.get("id")) for x in base.get("locations") or [] if isinstance(x, dict)}
    seen_npc = {str(x.get("name", "")) for x in base.get("npcs") or [] if isinstance(x, dict)}
    seen_comp = {str(x.get("name", "")) for x in base.get("companions") or [] if isinstance(x, dict)}
    for dlc in dlc_metas:
        did = str(dlc.get("id"))
        dlc["dlc_parent"] = main_id
        base["dlc_worlds"].append(did)
        base["dlc_names"].append(str(dlc.get("name") or did))
        # 背景：作为 DLC 补遗追加，主书正文保持第一段
        dlc_bg = str(dlc.get("background") or "").strip()
        if dlc_bg and dlc_bg not in str(base.get("background") or ""):
            base["background"] = (str(base.get("background") or "").rstrip() +
                                 "\n\n【DLC · " + str(dlc.get("name") or did) + "】\n" + dlc_bg).strip()
        # 地点：同名跳过；id 冲突时加前缀
        book_locs = dlc.get("worldbook", {}).get("locations") or dlc.get("locations") or []
        for row in book_locs:
            if not isinstance(row, dict) or not row.get("name"):
                continue
            name = str(row.get("name"))
            if name.casefold() in seen_names:
                continue
            new = copy.deepcopy(row)
            oid = str(new.get("id") or "")
            if not oid or oid in seen_ids:
                oid = "dlc-" + did[-6:] + "-" + (oid or "loc")
                n = 2
                while oid in seen_ids:
                    oid = "dlc-" + did[-6:] + "-" + (oid.rsplit("-", 1)[-1] if oid.count("-") else "loc") + str(n)
                    n += 1
            new["id"] = oid
            new["dlc"] = did
            seen_names.add(name.casefold())
            seen_ids.add(oid)
            base.setdefault("locations", []).append(new)
            base["worldbook"]["locations"].append(copy.deepcopy(new))
        # 规则 / 传说
        book_rules = dlc.get("worldbook", {}).get("rules") or deep_list(dlc.get("rules"))
        base["worldbook"]["rules"] = _merge_text_lists(base["worldbook"].get("rules") or [], book_rules)
        base.setdefault("rules", [])
        base["rules"] = _merge_text_lists(base.get("rules") or [], book_rules)
        book_lore = dlc.get("worldbook", {}).get("lore") or deep_list(dlc.get("legends"))
        base["worldbook"]["lore"] = _merge_text_lists(base["worldbook"].get("lore") or [], book_lore)
        # NPC / 同行
        for bucket, seen in (("npcs", seen_npc), ("companions", seen_comp)):
            dst = base.setdefault(bucket, [])
            for row in dlc.get(bucket) or []:
                if isinstance(row, dict) and row.get("name") and str(row["name"]) not in seen:
                    seen.add(str(row["name"]))
                    dst.append(copy.deepcopy(row))
        # 剧本元数据（如有）
        if dlc.get("scripts"):
            base["scripts"] = _merge_scripts(base.get("scripts") or [], dlc.get("scripts") or [])

    wm.compose_meta_layers(base, dlc_metas)
    return base


def deep_list(value: Any) -> list[Any]:
    return list(value) if isinstance(value, (list, tuple)) else []


def _merge_scripts(base: list[Any], extra: list[Any]) -> list[Any]:
    out = [dict(x) for x in base if isinstance(x, dict)]
    seen = {str(x.get("id")) for x in out if x.get("id")}
    for item in extra:
        if not isinstance(item, dict) or not item.get("id") or item["id"] in seen:
            continue
        seen.add(item["id"])
        out.append(dict(item))
    return out


# ---------------------------------------------------------------------------
# 剧本列表
# ---------------------------------------------------------------------------
def main_scripts(main_id: str) -> list[dict[str, Any]]:
    return ss.scripts_for(main_id)


def dlc_script_candidates(main_id: str, dlc_ids: list[str] | None = None) -> list[dict[str, Any]]:
    """可插入的 DLC 剧本：挂在选中的 DLC 书下，或主书下标明兼容这些 DLC 的剧本。"""
    dlc_ids = [str(x) for x in (dlc_ids or [])]
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for did in dlc_ids:
        for row in ss.scripts_for(did):
            if row["id"] not in seen:
                seen.add(row["id"])
                out.append(row)
    for row in ss.scripts_for(main_id):
        compat = set(str(x) for x in (row.get("dlc_worlds") or []))
        if compat & set(dlc_ids) and row["id"] not in seen:
            seen.add(row["id"])
            out.append(row)
    return out


# ---------------------------------------------------------------------------
# 创建 / 打开对话
# ---------------------------------------------------------------------------
def _next_number(main_id: str, root: Path | str | None = None) -> int:
    rows = [x for x in list_conversations(root) if x.get("main_world") == main_id]
    nums = []
    for row in rows:
        m = re.search(r"(\d{3})$", str(row.get("title") or ""))
        if m:
            nums.append(int(m.group(1)))
    return (max(nums) if nums else 0) + 1


def _default_loc(meta: dict[str, Any]) -> str:
    wc.ensure_locations(meta)
    locs = [x for x in (meta.get("locations") or []) if isinstance(x, dict) and x.get("id")]
    real = [x for x in locs if not x.get("placeholder")]
    return str((real or locs)[0]["id"]) if (real or locs) else "start"


def create_conversation(
    main_id: str,
    *,
    dlc_ids: list[str] | None = None,
    script_id: str = "",
    dlc_script_ids: list[str] | None = None,
    character_id: str = "",
    pov: str = "",
    title: str = "",
    root: Path | str | None = None,
) -> dict[str, Any]:
    if main_id not in wc.WORLD_INDEX:
        raise ValueError("主世界书不存在。")
    base_meta = wc.WORLD_INDEX[main_id]
    meta = compose_world_meta(main_id, dlc_ids)
    main_scripts = ss.scripts_for(main_id)
    main_script = next((x for x in main_scripts if x["id"] == script_id), None) if script_id else None
    if script_id and main_script is None:
        raise ValueError("选中的剧本不在这本世界书下。")
    perms = ss.normalize_permissions((main_script or {}).get("permissions"))
    dlc_scripts: list[dict[str, Any]] = []
    if dlc_script_ids:
        if not perms.get("dlc_scripts", True):
            raise ValueError("这个剧本不允许额外插入 DLC 剧本。")
        candidates = {x["id"]: x for x in dlc_script_candidates(main_id, dlc_ids)}
        for sid in dlc_script_ids:
            if sid in candidates:
                dlc_scripts.append(candidates[sid])
    active_scripts = ([main_script] if main_script else []) + dlc_scripts
    meta["scripts"] = _merge_scripts(meta.get("scripts") or [], active_scripts)
    meta["active_script_ids"] = [x["id"] for x in active_scripts]
    meta["script_permissions"] = perms
    # 视角：不允许切换时固定为世界书默认视角
    default_pov = wc.pov_of(base_meta)
    if not perms.get("pov_switch", True):
        use_pov = str((main_script or {}).get("pov") or default_pov)
        if use_pov not in {x["id"] for x in wc.POVS}:
            use_pov = default_pov
    else:
        use_pov = str(pov or default_pov)
        if use_pov not in {x["id"] for x in wc.POVS}:
            use_pov = default_pov
    meta["pov"] = use_pov
    # 角色
    card = next((x for x in wc.CHARACTERS if x.get("id") == character_id), None) if character_id else None
    if card is None and character_id:
        # 允许按名字兜底（老数据可能没有 id）
        card = next((x for x in wc.CHARACTERS if x.get("name") == character_id), None)
    if card is not None:
        meta["character"] = copy.deepcopy(card)
        meta["character_id"] = str(card.get("id") or character_id)
        meta["protagonist_name"] = str(card.get("name") or "")
    else:
        meta["character_id"] = ""
    if not perms.get("custom_characters", True):
        meta["custom_characters"] = False
    loc_id = _default_loc(meta)
    name = str(base_meta.get("name") or "未命名世界")
    if not title:
        title = name + " %03d" % _next_number(main_id, root)
    cid = "conv-" + uuid.uuid4().hex[:8]
    record = {
        "version": VERSION,
        "id": cid,
        "title": re.sub(r"\s+", " ", str(title)).strip()[:80],
        "main_world": main_id,
        "main_name": name,
        "dlc_worlds": list(meta.get("dlc_worlds") or []),
        "dlc_names": list(meta.get("dlc_names") or []),
        "script_id": script_id if main_script else "",
        "script_title": str((main_script or {}).get("title") or ""),
        "dlc_script_ids": [x["id"] for x in dlc_scripts],
        "dlc_script_titles": [x["title"] for x in dlc_scripts],
        "character_id": str(meta.get("character_id") or ""),
        "character_name": str((card or {}).get("name") or ""),
        "pov": use_pov,
        "loc_id": loc_id,
        "created_at": time.strftime("%Y-%m-%d %H:%M"),
        "updated_at": time.strftime("%Y-%m-%d %H:%M"),
        "meta": meta,
    }
    save_conversation(record, root)
    return record


def engine_for(cid: str, root: Path | str | None = None) -> wc.WorldEngine:
    record = load_conversation(cid, root)
    if record is None:
        raise KeyError("unknown conversation: " + cid)
    engine = wc.WorldEngine(
        record["main_world"],
        meta=copy.deepcopy(record.get("meta") or None),
        data_path=conversation_dir(cid, root),
    )
    card = (record.get("meta") or {}).get("character")
    if isinstance(card, dict) and card:
        engine.apply_character(card)
    loc_id = str(record.get("loc_id") or "")
    valid = {x["id"] for x in engine.meta.get("locations") or [] if isinstance(x, dict)}
    if loc_id not in valid:
        loc_id = _default_loc(engine.meta)
        record["loc_id"] = loc_id
        save_conversation(record, root)
    engine.ensure_map_for(loc_id)
    _register_engine(cid, engine)
    return engine


def update_after_turn(cid: str, result: dict[str, Any], root: Path | str | None = None) -> dict[str, Any] | None:
    record = load_conversation(cid, root)
    if record is None:
        return None
    travel = result.get("travel") if isinstance(result.get("travel"), dict) else None
    if travel and travel.get("to_loc"):
        record["loc_id"] = travel["to_loc"]
    return save_conversation(record, root)


__all__ = [
    "compose_world_meta", "conversation_dir", "conversations_root", "create_conversation",
    "deep_list", "delete_conversation", "dlc_script_candidates", "dlc_worlds_for",
    "engine_for", "list_conversations", "load_conversation", "main_scripts",
    "save_conversation", "touch", "update_after_turn", "close_engines",
]
