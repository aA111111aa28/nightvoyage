"""夜航 · 世界书：社区创作存储与运行时注册。

用户发布的世界书 / 角色 / 规则 / 模组 / 插件，都落在一个 JSON 文件里；
应用启动时调用 register()，把可执行的部分挂进 world_core 的运行时索引。
插件是「提示词型」：只往 DM 提示里加一段规则，不执行任何用户代码。
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import world_core as wc
from world_audit import FLAGGED_TAG

ROOT = wc.DATA_ROOT
STORE = ROOT / "data" / "community" / "items.json"

KINDS = {
    "worldbook": "世界书",
    "character": "角色",
    "ruleset": "规则",
    "module": "模组",
    "plugin": "插件",
}

COLORS = ["#e8c372", "#c98f5a", "#d4736a", "#e08fa8", "#b79cf0",
          "#9aa7bd", "#7fb4e6", "#6fc7c0", "#8fbf8f", "#e5e0d2"]


def _path(root=None) -> Path:
    return Path(root) / "items.json" if root else STORE


def load(root=None) -> list[dict]:
    path = _path(root)
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [x for x in raw if isinstance(x, dict) and x.get("id") and x.get("kind")] if isinstance(raw, list) else []


def _save(items: list[dict], root=None) -> None:
    path = _path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def new_id(kind: str, title: str) -> str:
    seed = (kind + "|" + title + "|" + str(time.time())).encode("utf-8")
    return "u-" + kind[:2] + "-" + hashlib.sha1(seed).hexdigest()[:8]


def publish(kind: str, title: str, author: str, data: dict, root=None) -> dict:
    if kind not in KINDS:
        raise ValueError("未知的创作类型：" + str(kind))
    title = (title or "").strip()
    if not title:
        raise ValueError("标题不能为空")
    item = {
        "id": new_id(kind, title),
        "kind": kind,
        "title": title[:60],
        "author": (author or "无名旅人").strip()[:24],
        "created": time.strftime("%Y-%m-%d %H:%M"),
        "data": data,
    }
    if kind in ("worldbook", "character", "ruleset", "module"):
        item["data"].setdefault("id", item["id"])
        item["data"]["custom"] = True
        item["data"]["author"] = item["author"]
    items = load(root)
    items.append(item)
    _save(items, root)
    register(root)
    return item


def _worlds_dir(root=None) -> Path:
    return (Path(root) / "worlds") if root else (ROOT / "data" / "worlds")


def _purge_plugin(plugin_id: str, root=None) -> None:
    """删除社区插件时，把它从各世界的安装清单里一并摘掉。"""
    base = _worlds_dir(root)
    if not base.exists():
        return
    for path in base.glob("*/plugins.json"):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(raw, dict):
            continue
        raw["enabled"] = [x for x in (raw.get("enabled") or []) if x != plugin_id]
        raw["custom"] = [x for x in (raw.get("custom") or [])
                         if not (isinstance(x, dict) and x.get("id") == plugin_id)]
        try:
            path.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            continue

def delete(item_id: str, root=None) -> bool:
    items = load(root)
    hit = next((x for x in items if x["id"] == item_id), None)
    if not hit:
        return False
    _detach(hit)
    if hit.get("kind") == "plugin":
        _purge_plugin(hit["id"], root)
    _save([x for x in items if x["id"] != item_id], root)
    return True


def by_kind(kind: str, root=None) -> list[dict]:
    return [x for x in load(root) if x.get("kind") == kind]


def register(root=None) -> None:
    """把已发布内容挂进运行时。可反复调用，已存在则跳过。"""
    for item in load(root):
        kind = item.get("kind")
        data = item.get("data") or {}
        if kind == "worldbook":
            _register_world(item, data)
        elif kind == "character":
            _register_character(item, data)
        elif kind == "ruleset":
            _register_ruleset(item, data)
        elif kind == "module":
            _register_module(item, data)


def _detach(item: dict) -> None:
    kind = item.get("kind")
    data = item.get("data") or {}
    item_id = item.get("id")
    target_id = data.get("id") or item_id
    if kind == "worldbook":
        meta = wc.WORLD_INDEX.pop(target_id, None)
        if meta and meta.get("custom"):
            wc.WORLDS[:] = [w for w in wc.WORLDS if w.get("id") != target_id]
    elif kind == "character":
        wc.CHARACTERS[:] = [c for c in wc.CHARACTERS if c.get("id") != target_id]
    elif kind == "ruleset":
        wc.RULESETS[:] = [r for r in wc.RULESETS if r.get("id") != target_id]
    elif kind == "module":
        wc.MODULES[:] = [m for m in wc.MODULES if m.get("id") != target_id]


def _register_world(item: dict, data: dict) -> None:
    wid = data.get("id") or item["id"]
    if wid in wc.WORLD_INDEX:
        return
    meta = dict(data)
    meta["id"] = wid
    meta["custom"] = True
    meta["author"] = item.get("author", "")
    meta["name"] = meta.get("name") or item.get("title") or "未命名世界"
    meta.setdefault("subtitle", "一本还没有人走完的书")
    meta.setdefault("era", "未记年")
    meta.setdefault("blurb", meta.get("subtitle", ""))
    meta.setdefault("difficulty", "中")
    meta.setdefault("tags", [])
    meta.setdefault("accent", "#b79cf0")
    meta.setdefault("accent2", "#7fb4e6")
    meta.setdefault("pov", "ttrpg")
    meta.setdefault("companions", [])
    if data.get("dlc_parent"):
        meta["dlc_parent"] = str(data.get("dlc_parent") or "")[:60]
    if isinstance(data.get("scripts"), list):
        meta["scripts"] = [dict(x) for x in data["scripts"] if isinstance(x, dict) and x.get("id")]
    # 世界书只写世界观：背景、规则、地点、传说四栏都保留下来，
    # 并确保 meta["locations"] 与 worldbook["locations"] 是同一份清单。
    book = dict(meta.get("worldbook") or {})
    if not isinstance(book.get("lore"), list):
        book["lore"] = []
    book["lore"] = [str(x) for x in book["lore"] if str(x or "").strip()]
    if not book["lore"]:
        book["lore"] = [meta.get("blurb") or "这本书的第一页还是空白。"]
    if not isinstance(book.get("history"), list):
        book["history"] = []
    if not isinstance(book.get("factions"), list):
        book["factions"] = []
    if not isinstance(book.get("rules"), list):
        book["rules"] = []
    if not isinstance(book.get("rumors"), list):
        book["rumors"] = []
    if meta.get("rules_mode") == "preset" or meta.get("ruleset"):
        # 套用规则库时，世界层面不再单独写规则；规则书由引擎注入。
        if meta.get("rules_mode") == "preset":
            book["rules"] = []
    locations = []
    seen_locs = set()
    for bucket in (meta.get("locations"), book.get("locations")):
        if isinstance(bucket, list):
            for row in bucket:
                if isinstance(row, dict) and str(row.get("name") or "").strip():
                    key = str(row.get("id") or "").strip() or ("name:" + str(row.get("name") or "").strip())
                    if key not in seen_locs:
                        seen_locs.add(key)
                        locations.append(dict(row))
    for i, row in enumerate(locations, 1):
        if not str(row.get("id") or "").strip():
            row["id"] = "loc-%d" % i
    book["locations"] = [dict(x) for x in locations]
    meta["locations"] = [dict(x) for x in locations]
    meta["worldbook"] = book
    meta.setdefault("npcs", [])
    meta.setdefault("background", "")
    meta.setdefault("ruleset", "")
    meta.setdefault("rules_mode", "preset" if meta.get("ruleset") else "custom")
    wc.ensure_locations(meta)
    review = meta.get("review") if isinstance(meta.get("review"), dict) else {}
    if review.get("flagged"):
        tags = meta.get("tags") if isinstance(meta.get("tags"), list) else []
        if FLAGGED_TAG not in tags:
            tags.append(FLAGGED_TAG)
        meta["tags"] = tags
    wc.WORLDS.append(meta)
    wc.WORLD_INDEX[wid] = meta


def _register_character(item: dict, data: dict) -> None:
    cid = data.get("id") or item["id"]
    if any(c.get("id") == cid for c in wc.CHARACTERS):
        return
    row = {
        "id": cid,
        "name": (data.get("name") or item.get("title") or "无名者")[:12],
        "role": (data.get("role") or "旅人")[:12],
        "line": data.get("line") or "",
        "quote": data.get("quote") or data.get("line") or "",
        "world": data.get("world") or "",
        "color": data.get("color") or COLORS[len(wc.CHARACTERS) % len(COLORS)],
        "stats": data.get("stats") or {"体质": 6, "理智": 6, "声望": 4},
        "gear": data.get("gear") or [],
        "custom": True,
        "author": item.get("author", ""),
    }
    wc.CHARACTERS.append(row)


def _register_ruleset(item: dict, data: dict) -> None:
    rid = data.get("id") or item["id"]
    if any(r.get("id") == rid for r in wc.RULESETS):
        return
    wc.RULESETS.append({
        "id": rid,
        "tag": (data.get("tag") or "社区")[:8],
        "name": (data.get("name") or item.get("title") or "无名规则")[:24],
        "desc": data.get("desc") or "",
        "bullets": data.get("bullets") or [],
        "custom": True,
        "author": item.get("author", ""),
    })


def _register_module(item: dict, data: dict) -> None:
    mid = data.get("id") or item["id"]
    if any(m.get("id") == mid for m in wc.MODULES):
        return
    wc.MODULES.append({
        "id": mid,
        "title": (data.get("title") or item.get("title") or "无名模组")[:40],
        "world": data.get("world") or (wc.WORLDS[0]["id"] if wc.WORLDS else "ashen"),
        "level": data.get("level") or "1–3 级",
        "players": data.get("players") or "1–4 人",
        "length": data.get("length") or "1 次聚会",
        "pitch": data.get("pitch") or "",
        "hooks": data.get("hooks") or [],
        "scenes": data.get("scenes") or [],
        "reward": data.get("reward") or "一段没人记得的往事。",
        "permissions": data.get("permissions") if isinstance(data.get("permissions"), dict) else {},
        "dlc_worlds": data.get("dlc_worlds") if isinstance(data.get("dlc_worlds"), list) else [],
        "ai_check": data.get("ai_check") if isinstance(data.get("ai_check"), dict) else None,
        "pov": data.get("pov") or "",
        "custom": True,
        "author": item.get("author", ""),
    })


def world_meta(wid: str) -> dict | None:
    return wc.WORLD_INDEX.get(wid)