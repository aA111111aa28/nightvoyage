"""夜航 · 世界书：剧本存储（v2.0）。

剧本从属世界书：没有「通用剧本」大页面，所有剧本都挂在一本世界书（主书或 DLC 书）下。
存储位置：data/scripts.json（附挂在世界书社区数据里的 scripts 也会被读入）。
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

import world_core as wc

PERMISSION_LABELS: list[tuple[str, str, str]] = [
    ("custom_opening", "开放自定义开局", "玩家可以自己写开场，而不必照剧本第一幕开始。"),
    ("custom_characters", "允许自建人物", "玩家可以带自己的角色卡，或临时插入自定义人物。"),
    ("dlc_scripts", "允许额外 DLC 剧本", "玩家可以再选兼容的 DLC 剧本一起开局。"),
    ("pov_switch", "允许切换叙述视角", "玩家可以在开局时选择第一/第二/第三人称或跑团视角。"),
]
DEFAULT_PERMISSIONS = {key: True for key, _name, _desc in PERMISSION_LABELS}


def _clean(value: Any, limit: int = 80) -> str:
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(value or "")).strip()
    return re.sub(r"\s+", " ", text)[:limit]


def _list_clean(value: Any, limit: int = 6, item_limit: int = 160) -> list[str]:
    if isinstance(value, str):
        value = [x for x in re.split(r"[\n；;]+", value) if x.strip()]
    out: list[str] = []
    for item in value or []:
        text = _clean(item, item_limit)
        if text and text not in out:
            out.append(text)
        if len(out) >= limit:
            break
    return out


def scripts_path(root: Path | str | None = None) -> Path:
    return (Path(root) / "scripts.json") if root else (wc.DATA_ROOT / "data" / "scripts.json")


def _load_file(root: Path | str | None = None) -> list[dict[str, Any]]:
    path = scripts_path(root)
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [x for x in raw if isinstance(x, dict) and x.get("id")] if isinstance(raw, list) else []


def _save_file(rows: list[dict[str, Any]], root: Path | str | None = None) -> None:
    path = scripts_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def normalize_permissions(raw: Any) -> dict[str, bool]:
    out = dict(DEFAULT_PERMISSIONS)
    if isinstance(raw, dict):
        for key in out:
            if key in raw:
                out[key] = bool(raw.get(key))
    return out


def normalize_script(raw: Any, world_id: str = "") -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    title = _clean(raw.get("title") or raw.get("name"), 40)
    pitch = _clean(raw.get("pitch") or raw.get("summary") or raw.get("blurb"), 300)
    scenes = _list_clean(raw.get("scenes"), 6, 180)
    if isinstance(raw.get("scenes"), list):
        rows = []
        for item in raw.get("scenes") or []:
            if isinstance(item, (list, tuple)):
                rows.append("：".join([_clean(x, 90) for x in item if _clean(x, 90)]))
            else:
                rows.append(_clean(item, 180))
        scenes = _list_clean(rows, 6, 180)
    hooks = _list_clean(raw.get("hooks"), 6, 160)
    reward = _clean(raw.get("reward"), 80) or "一段没人记得的往事。"
    if not title or not (pitch or scenes or hooks):
        return None
    dlc_worlds = _list_clean(raw.get("dlc_worlds"), 6, 60)
    ai_check = raw.get("ai_check") if isinstance(raw.get("ai_check"), dict) else {}
    out = {
        "id": _clean(raw.get("id"), 48) or ("scr-" + hashlib.sha1((title + "|" + str(time.time())).encode("utf-8")).hexdigest()[:8]),
        "world": _clean(raw.get("world") or raw.get("world_id") or world_id, 60) or world_id,
        "title": title,
        "level": _clean(raw.get("level"), 12) or "1–3 级",
        "players": _clean(raw.get("players"), 12) or "1–4 人",
        "length": _clean(raw.get("length"), 12) or "2 次聚会",
        "pitch": pitch,
        "scenes": scenes,
        "hooks": hooks,
        "reward": reward,
        "permissions": normalize_permissions(raw.get("permissions")),
        "dlc_worlds": dlc_worlds,
        "ai_check": {
            "engine": _clean(ai_check.get("engine"), 12),
            "issues": [x for x in (ai_check.get("issues") or []) if isinstance(x, dict)][:8],
            "checked_at": _clean(ai_check.get("checked_at"), 32),
        } if ai_check else {},
        "author": _clean(raw.get("author"), 24),
        "created_at": _clean(raw.get("created_at"), 32),
    }
    return out


def _embedded_scripts(world_id: str) -> list[dict[str, Any]]:
    meta = wc.WORLD_INDEX.get(world_id) or {}
    out = []
    for item in meta.get("scripts") or []:
        row = normalize_script(item, world_id)
        if row:
            out.append(row)
    return out


def all_scripts(root: Path | str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in _load_file(root):
        row = normalize_script(item, item.get("world", ""))
        if row and row["id"] not in seen:
            seen.add(row["id"])
            rows.append(row)
    for wid in list(wc.WORLD_INDEX):
        for item in _embedded_scripts(wid):
            if item["id"] not in seen:
                seen.add(item["id"])
                rows.append(item)
    return rows


def scripts_for(world_id: str, root: Path | str | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in _embedded_scripts(world_id) + [x for x in _load_file(root) if x.get("world") == world_id]:
        row = normalize_script(item, world_id)
        if row and row["id"] not in seen:
            seen.add(row["id"])
            out.append(row)
    return out


def get_script(script_id: str, root: Path | str | None = None) -> dict[str, Any] | None:
    for row in all_scripts(root):
        if row["id"] == script_id:
            return row
    return None


def add_script(world_id: str, data: Any, author: str = "", root: Path | str | None = None) -> dict[str, Any]:
    if world_id not in wc.WORLD_INDEX:
        raise ValueError("剧本必须挂在一本已发布的世界书下。")
    row = normalize_script(data, world_id)
    if row is None:
        raise ValueError("剧本至少要有标题与梗概/三幕/钩子。")
    row["world"] = world_id
    row["author"] = _clean(author, 24)
    row["created_at"] = row.get("created_at") or time.strftime("%Y-%m-%d %H:%M")
    rows = [x for x in _load_file(root) if x.get("id") != row["id"]]
    rows.append(row)
    _save_file(rows, root)
    # 同步一份到内存里的世界 meta，方便本轮立刻读取
    meta = wc.WORLD_INDEX.get(world_id)
    if meta is not None:
        meta_scripts = [x for x in (meta.get("scripts") or []) if isinstance(x, dict) and x.get("id") != row["id"]]
        meta_scripts.append(dict(row))
        meta["scripts"] = meta_scripts
    return row


def update_script(script_id: str, patch: dict[str, Any], root: Path | str | None = None) -> dict[str, Any] | None:
    rows = _load_file(root)
    hit = next((x for x in rows if x.get("id") == script_id), None)
    if hit is None:
        row = get_script(script_id, root)
        if row is None:
            return None
        hit = dict(row)
        rows.append(hit)
    hit.update(patch or {})
    row = normalize_script(hit, hit.get("world", ""))
    if row is None:
        return None
    rows = [x for x in rows if x.get("id") != script_id] + [row]
    _save_file(rows, root)
    meta = wc.WORLD_INDEX.get(row.get("world", ""))
    if meta is not None:
        meta_scripts = [x for x in (meta.get("scripts") or []) if isinstance(x, dict) and x.get("id") != row["id"]]
        meta_scripts.append(dict(row))
        meta["scripts"] = meta_scripts
    return row


def delete_script(script_id: str, root: Path | str | None = None) -> bool:
    rows = _load_file(root)
    kept = [x for x in rows if x.get("id") != script_id]
    changed = len(kept) != len(rows)
    if changed:
        _save_file(kept, root)
    for meta in wc.WORLD_INDEX.values():
        if isinstance(meta.get("scripts"), list):
            before = len(meta["scripts"])
            meta["scripts"] = [x for x in meta["scripts"] if isinstance(x, dict) and x.get("id") != script_id]
            changed = changed or len(meta["scripts"]) != before
    return changed


def permissions_brief(script: dict[str, Any] | None) -> str:
    perms = normalize_permissions((script or {}).get("permissions"))
    lines = []
    for key, name, _desc in PERMISSION_LABELS:
        lines.append(name + "：" + ("允许" if perms.get(key) else "不允许"))
    return "；".join(lines)


__all__ = [
    "DEFAULT_PERMISSIONS", "PERMISSION_LABELS", "add_script", "all_scripts",
    "delete_script", "get_script", "normalize_permissions", "normalize_script",
    "permissions_brief", "scripts_for", "scripts_path", "update_script",
]
