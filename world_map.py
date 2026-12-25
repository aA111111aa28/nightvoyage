"""夜航 · 世界书：分层向量节点地图（v2.0）。

地图不是像素生图，而是可读、可查、可推演的多层有向节点图：
  - terrain（地形图）：地点节点 + 山脊/河流/林线/沼泽等地形特征
  - climate（气候图）：寒带/温带/湿热带等气候带
  - region（政区图）：势力/领地与所属地点
  - route（路线图）：地点之间的道路/水路连接
  - custom（自定义图）：作者自带的任意节点图

坐标统一为 0~100 的归一化平面（x 向东，y 向南），渲染时按版面缩放。
未知节点由运行态（存档里的 discovered 集合）决定是否可见；本模块只负责纯数据。
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import Any

LAYER_KINDS: list[tuple[str, str]] = [
    ("terrain", "地形图"),
    ("climate", "气候图"),
    ("region", "政区图"),
    ("route", "路线图"),
    ("custom", "自定义图"),
]
LAYER_LABELS = dict(LAYER_KINDS)
DEFAULT_LAYER_KINDS = ("terrain", "climate", "region", "route")

NODE_KIND_LABELS = {
    "location": "地点",
    "town": "城镇",
    "landmark": "地标",
    "terrain": "地形",
    "water": "水系",
    "faction": "势力",
    "region": "区域",
    "waypoint": "过渡地形",
    "unknown": "未探明",
}
EDGE_KIND_LABELS = {
    "road": "道路",
    "trail": "小径",
    "river": "河流",
    "sea": "海路",
    "pass": "隘口",
    "border": "边界",
    "route": "路线",
    "near": "相邻",
}
_NODE_KINDS = set(NODE_KIND_LABELS)
_EDGE_KINDS = set(EDGE_KIND_LABELS)


def _clean(value: Any, limit: int = 80) -> str:
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(value or "")).strip()
    return re.sub(r"\s+", " ", text)[:limit]


def _num(value: Any, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return float(default)
    if math.isnan(number) or math.isinf(number):
        return float(default)
    return number


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _hash01(seed: str, salt: str = "") -> float:
    raw = hashlib.sha1((seed + "|" + salt).encode("utf-8")).hexdigest()
    return int(raw[:8], 16) / float(0xFFFFFFFF)


def _node_id(name: str, taken: set[str]) -> str:
    base = "n-" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    out = base
    n = 2
    while out in taken:
        out = base + "-" + str(n)
        n += 1
    taken.add(out)
    return out


def _layer_kind(raw: Any, fallback: str = "custom") -> str:
    kind = _clean(raw, 24).lower()
    return kind if kind in LAYER_LABELS else fallback


def normalize_node(row: Any, taken: set[str] | None = None) -> dict[str, Any] | None:
    if not isinstance(row, dict):
        return None
    taken = taken if taken is not None else set()
    name = _clean(row.get("name") or row.get("label") or row.get("title"), 40)
    if not name:
        return None
    raw_id = _clean(row.get("id"), 48).replace(" ", "-")
    if raw_id:
        if raw_id in taken:
            raw_id = _node_id(name, taken)
        else:
            taken.add(raw_id)
        nid = raw_id
    else:
        nid = _node_id(name, taken)
    kind = _clean(row.get("kind"), 24).lower()
    if kind not in _NODE_KINDS:
        kind = "location" if row.get("loc_id") else "waypoint"
    out: dict[str, Any] = {
        "id": nid,
        "name": name,
        "kind": kind,
        "x": round(_clamp(_num(row.get("x"), 50.0)), 1),
        "y": round(_clamp(_num(row.get("y"), 50.0)), 1),
    }
    loc_id = _clean(row.get("loc_id"), 60)
    if loc_id:
        out["loc_id"] = loc_id
    tags = row.get("tags")
    if isinstance(tags, (list, tuple)):
        clean_tags = [_clean(x, 16) for x in tags if _clean(x, 16)]
        if clean_tags:
            out["tags"] = clean_tags[:6]
    for key, limit in (("label", 24), ("note", 160)):
        text = _clean(row.get(key), limit)
        if text:
            out[key] = text
    return out


def normalize_edge(row: Any, nodes: dict[str, dict], raw: Any = None) -> dict[str, Any] | None:
    if isinstance(row, (list, tuple)) and len(row) >= 2:
        row = {"from": row[0], "to": row[1]}
    if not isinstance(row, dict):
        return None
    src = _clean(row.get("from") or row.get("a") or row.get("source"), 48)
    dst = _clean(row.get("to") or row.get("b") or row.get("target"), 48)
    if src and src not in nodes:
        hit = next((n for n in nodes.values() if n["name"] == src), None)
        if hit:
            src = hit["id"]
    if dst and dst not in nodes:
        hit = next((n for n in nodes.values() if n["name"] == dst), None)
        if hit:
            dst = hit["id"]
    if not src or not dst or src == dst or src not in nodes or dst not in nodes:
        return None
    kind = _clean(row.get("kind"), 16).lower()
    if kind not in _EDGE_KINDS:
        kind = "route"
    out: dict[str, Any] = {"from": src, "to": dst, "kind": kind}
    label = _clean(row.get("label"), 24)
    if label:
        out["label"] = label
    steps = row.get("steps")
    if steps is not None:
        try:
            out["steps"] = max(1, min(6, int(_num(steps, 1))))
        except (TypeError, ValueError):
            pass
    return out


def normalize_layers(value: Any) -> list[dict[str, Any]]:
    """把任意来源的图层整理成稳定结构；坏数据安静丢弃。"""
    if isinstance(value, dict):
        if isinstance(value.get("layers"), list):
            value = value.get("layers")
        elif value.get("nodes") or value.get("edges"):
            value = [value]
        else:
            value = []
    if not isinstance(value, (list, tuple)):
        return []
    out: list[dict[str, Any]] = []
    seen_kinds: set[str] = set()
    for raw in value:
        if not isinstance(raw, dict):
            continue
        kind = _layer_kind(raw.get("kind") or raw.get("id"), "custom")
        layer_key = kind
        if layer_key in seen_kinds:
            continue
        label = _clean(raw.get("name") or raw.get("label"), 24) or LAYER_LABELS.get(kind, "自定义图")
        nodes: list[dict[str, Any]] = []
        taken: set[str] = set()
        raw_nodes = raw.get("nodes")
        if isinstance(raw_nodes, dict):
            raw_nodes = [dict(v, name=k) for k, v in raw_nodes.items() if isinstance(v, dict)]
        if isinstance(raw_nodes, list):
            for item in raw_nodes:
                node = normalize_node(item, taken)
                if node:
                    nodes.append(node)
        node_map = {n["id"]: n for n in nodes}
        edges: list[dict[str, Any]] = []
        seen_edges: set[tuple] = set()
        raw_edges = raw.get("edges") if isinstance(raw.get("edges"), list) else raw.get("links")
        if isinstance(raw_edges, (list, tuple)):
            for item in raw_edges:
                edge = normalize_edge(item, node_map)
                if not edge:
                    continue
                key = (edge["from"], edge["to"], edge["kind"])
                rev = (edge["to"], edge["from"], edge["kind"])
                if key in seen_edges or rev in seen_edges:
                    continue
                seen_edges.add(key)
                edges.append(edge)
        annotations: list[dict[str, Any]] = []
        raw_ann = raw.get("annotations")
        if isinstance(raw_ann, list):
            for item in raw_ann:
                if isinstance(item, str):
                    text = _clean(item, 120)
                    if text:
                        annotations.append({"text": text, "x": 6.0, "y": 8.0})
                elif isinstance(item, dict):
                    text = _clean(item.get("text") or item.get("label"), 120)
                    if text:
                        annotations.append({
                            "text": text,
                            "x": round(_clamp(_num(item.get("x"), 6.0)), 1),
                            "y": round(_clamp(_num(item.get("y"), 8.0)), 1),
                        })
        if not nodes and not edges and not annotations:
            continue
        layer: dict[str, Any] = {
            "id": kind,
            "kind": kind,
            "name": label,
            "nodes": nodes,
            "edges": edges,
            "annotations": annotations[:12],
            "generated": False,
        }
        caption = _clean(raw.get("caption"), 160)
        if caption:
            layer["caption"] = caption
        seen_kinds.add(layer_key)
        out.append(layer)
    return out


def _location_nodes(meta: dict[str, Any], seed: str) -> tuple[list[dict[str, Any]], dict[str, list[float]]]:
    locs = [x for x in (meta.get("locations") or []) if isinstance(x, dict) and x.get("name")]
    if not locs:
        name = _clean(meta.get("name"), 40) or "未名之地"
        locs = [{"id": "start", "name": name}]
    n = len(locs)
    positions: dict[str, list[float]] = {}
    nodes: list[dict[str, Any]] = []
    taken: set[str] = set()
    for i, loc in enumerate(locs):
        angle = -math.pi / 2 + (2 * math.pi * i / max(1, n))
        jitter = (_hash01(seed, loc["name"]) - 0.5) * 0.35
        radius_x = 29.0 + (_hash01(seed, loc["name"] + "x") - 0.5) * 7.0
        radius_y = 25.0 + (_hash01(seed, loc["name"] + "y") - 0.5) * 6.0
        x = round(_clamp(50 + radius_x * math.cos(angle + jitter)), 1)
        y = round(_clamp(50 + radius_y * math.sin(angle + jitter)), 1)
        loc_id = str(loc.get("id") or ("loc-%d" % (i + 1)))
        node = normalize_node({
            "name": loc["name"], "kind": "location", "x": x, "y": y,
            "loc_id": loc_id, "label": _clean(loc.get("name"), 12),
        }, taken)
        if node:
            nodes.append(node)
            positions[loc_id] = [x, y]
    return nodes, positions


def _nearest(nodes: list[dict[str, Any]], x: float, y: float) -> dict[str, Any] | None:
    if not nodes:
        return None
    return min(nodes, key=lambda n: (n["x"] - x) ** 2 + (n["y"] - y) ** 2)


def _default_terrain(meta: dict[str, Any], seed: str, loc_nodes: list[dict[str, Any]]) -> dict[str, Any]:
    nodes = [dict(n) for n in loc_nodes]
    taken = {n["id"] for n in nodes}
    width = max(6, len(loc_nodes) * 2)
    features = [
        ("北岭", "terrain", 50, 9),
        ("东河", "water", 91, 47),
        ("南林", "terrain", 47, 91),
        ("西泽", "water", 9, 55),
    ]
    feature_nodes = []
    for i, (name, kind, x, y) in enumerate(features):
        # 用地点名称做种子，让不同世界的山名有差异（但保持可读）
        prefix = _clean(meta.get("name"), 6) or "本地"
        fname = name if i % 2 == 0 else (prefix + name)
        node = normalize_node({
            "name": fname, "kind": kind,
            "x": round(_clamp(x + (_hash01(seed, name) - 0.5) * 8), 1),
            "y": round(_clamp(y + (_hash01(seed, name + "y") - 0.5) * 8), 1),
        }, taken)
        if node:
            nodes.append(node)
            feature_nodes.append(node)
    edges: list[dict[str, Any]] = []
    for i in range(len(loc_nodes)):
        if len(loc_nodes) > 2:
            a = loc_nodes[i]
            b = loc_nodes[(i + 1) % len(loc_nodes)]
            edges.append({"from": a["id"], "to": b["id"], "kind": "road", "label": "古道"})
    for node in feature_nodes:
        hit = _nearest(loc_nodes, node["x"], node["y"])
        if hit:
            edges.append({"from": hit["id"], "to": node["id"], "kind": "trail",
                          "label": EDGE_KIND_LABELS.get("trail", "小径")})
    return {
        "id": "terrain", "kind": "terrain", "name": LAYER_LABELS["terrain"],
        "nodes": nodes, "edges": edges,
        "annotations": [
            {"text": "地形图 · 由地点与地貌自动推演", "x": 3.5, "y": 6.0},
            {"text": "N ↑", "x": 93.0, "y": 6.0},
        ],
        "generated": True,
        "caption": "由世界书地点自动推演的分层底图。",
    }


def _default_climate(meta: dict[str, Any], seed: str) -> dict[str, Any]:
    taken: set[str] = set()
    specs = [
        ("北境寒带", "region", 50, 14, "高纬与山风，冬季漫长，夜里结霜。"),
        ("中境温带", "region", 50, 50, "四季分明，河谷与道路多在此处。"),
        ("南境湿热带", "region", 50, 86, "暖湿多雨，林泽与雾气终年不散。"),
    ]
    nodes = []
    for name, kind, x, y, note in specs:
        node = normalize_node({"name": name, "kind": kind, "x": x, "y": y, "note": note}, taken)
        if node:
            nodes.append(node)
    edges = [
        {"from": nodes[0]["id"], "to": nodes[1]["id"], "kind": "border", "label": "寒温分界"},
        {"from": nodes[1]["id"], "to": nodes[2]["id"], "kind": "border", "label": "温湿分界"},
    ] if len(nodes) == 3 else []
    return {
        "id": "climate", "kind": "climate", "name": LAYER_LABELS["climate"],
        "nodes": nodes, "edges": edges,
        "annotations": [{"text": "气候图 · 寒带 / 温带 / 湿热带", "x": 3.5, "y": 6.0}],
        "generated": True,
        "caption": "气候带由世界书自动推演，用来判断季节、天气与旅途消耗。",
    }


def _default_region(meta: dict[str, Any], seed: str, loc_nodes: list[dict[str, Any]]) -> dict[str, Any]:
    book = meta.get("worldbook") if isinstance(meta.get("worldbook"), dict) else {}
    factions = [x for x in (book.get("factions") or []) if isinstance(x, dict) and x.get("name")]
    names = [_clean(x.get("name"), 24) for x in factions if _clean(x.get("name"), 24)][:3]
    if not names:
        prefix = _clean(meta.get("name"), 4) or "本地"
        names = [prefix + "北境", prefix + "南境"]
    taken = {n["id"] for n in loc_nodes}
    nodes = [dict(n) for n in loc_nodes]
    regions: list[dict[str, Any]] = []
    for i, name in enumerate(names):
        x = 26 if len(names) > 1 else 50
        if len(names) == 3 and i == 1:
            x = 74
        elif len(names) == 3 and i == 2:
            x = 50
        y = 22 + (i * (56 / max(1, len(names) - 1))) if len(names) > 1 else 50
        node = normalize_node({"name": name, "kind": "faction", "x": x, "y": y}, taken)
        if node:
            nodes.append(node)
            regions.append(node)
    edges = []
    for node in loc_nodes:
        if regions:
            hit = _nearest(regions, node["x"], node["y"])
            if hit:
                edges.append({"from": hit["id"], "to": node["id"], "kind": "border", "label": "属地"})
    for i in range(len(regions) - 1):
        edges.append({"from": regions[i]["id"], "to": regions[i + 1]["id"], "kind": "border", "label": "交界"})
    return {
        "id": "region", "kind": "region", "name": LAYER_LABELS["region"],
        "nodes": nodes, "edges": edges,
        "annotations": [{"text": "政区图 · 势力与属地", "x": 3.5, "y": 6.0}],
        "generated": True,
        "caption": "政区层标出势力范围与地点归属。",
    }


def _default_route(meta: dict[str, Any], seed: str, loc_nodes: list[dict[str, Any]]) -> dict[str, Any]:
    nodes = [dict(n) for n in loc_nodes]
    edges: list[dict[str, Any]] = []
    for i in range(len(nodes)):
        a = nodes[i]
        b = nodes[(i + 1) % len(nodes)] if len(nodes) > 2 else None
        if b and a["id"] != b["id"]:
            edges.append({"from": a["id"], "to": b["id"], "kind": "road", "label": "驿道", "steps": 2})
    if len(nodes) == 2:
        edges.append({"from": nodes[0]["id"], "to": nodes[1]["id"], "kind": "road", "label": "驿道", "steps": 2})
    return {
        "id": "route", "kind": "route", "name": LAYER_LABELS["route"],
        "nodes": nodes, "edges": edges,
        "annotations": [{"text": "路线图 · 相邻地点（走一次前进一步）", "x": 3.5, "y": 6.0}],
        "generated": True,
        "caption": "路线层用于旅行：每条边有 1~3 步，走满才抵达下一地点。",
    }


def infer_layers(meta: dict[str, Any] | None, *, fill_defaults: bool = True) -> list[dict[str, Any]]:
    """世界的地图图层：作者自定义层优先，缺的默认层自动补齐。"""
    meta = meta if isinstance(meta, dict) else {}
    seed = str(meta.get("id") or "") + "|" + str(meta.get("name") or "")
    map_raw = meta.get("map") if isinstance(meta.get("map"), dict) else {}
    custom = normalize_layers(map_raw.get("layers"))
    by_kind = {layer["kind"]: layer for layer in custom}
    loc_nodes, _ = _location_nodes(meta, seed)
    if not fill_defaults:
        return list(by_kind.values())
    for kind in DEFAULT_LAYER_KINDS:
        if kind in by_kind:
            continue
        if kind == "terrain":
            by_kind[kind] = _default_terrain(meta, seed, loc_nodes)
        elif kind == "climate":
            by_kind[kind] = _default_climate(meta, seed)
        elif kind == "region":
            by_kind[kind] = _default_region(meta, seed, loc_nodes)
        elif kind == "route":
            by_kind[kind] = _default_route(meta, seed, loc_nodes)
    order = {kind: i for i, (kind, _name) in enumerate(LAYER_KINDS)}
    return sorted(by_kind.values(), key=lambda x: order.get(x["kind"], 99))


def merge_layers(base: list[dict[str, Any]] | None, extra: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """DLC 图层叠到主书：同名节点主书优先，新的节点/边/标注追加。"""
    merged = normalize_layers(base)
    by_kind = {layer["kind"]: layer for layer in merged}
    for layer in normalize_layers(extra):
        kind = layer["kind"]
        if kind not in by_kind:
            by_kind[kind] = dict(layer)
            continue
        target = by_kind[kind]
        names = {n["name"] for n in target["nodes"]}
        ids = {n["id"] for n in target["nodes"]}
        for node in layer["nodes"]:
            if node["name"] in names or node["id"] in ids:
                continue
            target["nodes"].append(dict(node))
            names.add(node["name"])
            ids.add(node["id"])
        edge_seen = {frozenset((e["from"], e["to"])) for e in target["edges"]}
        for edge in layer["edges"]:
            key = frozenset((edge["from"], edge["to"]))
            if edge["from"] in ids and edge["to"] in ids and key not in edge_seen:
                target["edges"].append(dict(edge))
                edge_seen.add(key)
        ann_seen = {a["text"] for a in target["annotations"]}
        for ann in layer["annotations"]:
            if ann["text"] not in ann_seen:
                target["annotations"].append(dict(ann))
                ann_seen.add(ann["text"])
    order = {kind: i for i, (kind, _name) in enumerate(LAYER_KINDS)}
    return sorted(by_kind.values(), key=lambda x: order.get(x["kind"], 99))


def travel_graph(meta: dict[str, Any] | None) -> dict[str, Any]:
    """把路线图（缺省回落地形图）提取成可走的无向图。"""
    layers = infer_layers(meta, fill_defaults=False)
    if not layers:
        layers = infer_layers(meta)
    by_kind = {layer["kind"]: layer for layer in layers}
    layer = by_kind.get("route") or by_kind.get("terrain") or next(iter(layers), None)
    if not layer:
        return {"nodes": {}, "edges": [], "adj": {}}
    nodes = {n["id"]: n for n in layer["nodes"]}
    edges = list(layer["edges"])
    adj: dict[str, list[dict[str, Any]]] = {nid: [] for nid in nodes}
    for edge in edges:
        a, b = edge["from"], edge["to"]
        if a in adj and b in adj:
            adj[a].append({"to": b, "edge": edge})
            adj[b].append({"to": a, "edge": edge})
    return {"nodes": nodes, "edges": edges, "adj": adj}


def location_node_ids(layer: dict[str, Any]) -> dict[str, str]:
    return {str(n["loc_id"]): n["id"] for n in layer.get("nodes", []) if n.get("loc_id")}


def neighbors(meta: dict[str, Any] | None, loc_id: str) -> list[str]:
    graph = travel_graph(meta)
    nodes = graph["nodes"]
    start = next((nid for nid, n in nodes.items() if n.get("loc_id") == loc_id), None)
    if not start:
        return []
    out: list[str] = []
    for step in graph["adj"].get(start, []):
        loc = nodes.get(step["to"], {}).get("loc_id")
        if loc and loc not in out:
            out.append(loc)
    return out


def path_between(meta: dict[str, Any] | None, start_loc: str, goal_loc: str) -> list[dict[str, Any]] | None:
    """返回从 start_loc 到 goal_loc 的路线段（含边），找不到返回 None。"""
    graph = travel_graph(meta)
    nodes = graph["nodes"]
    start = next((nid for nid, n in nodes.items() if n.get("loc_id") == start_loc), None)
    goal = next((nid for nid, n in nodes.items() if n.get("loc_id") == goal_loc), None)
    if not start or not goal:
        return None
    if start == goal:
        return []
    queue = [start]
    parent: dict[str, tuple[str, dict[str, Any]] | None] = {start: None}
    while queue:
        cur = queue.pop(0)
        if cur == goal:
            break
        for step in graph["adj"].get(cur, []):
            nxt = step["to"]
            if nxt in parent:
                continue
            parent[nxt] = (cur, step["edge"])
            queue.append(nxt)
    if goal not in parent:
        return None
    segments: list[dict[str, Any]] = []
    cur = goal
    while cur != start:
        prev, edge = parent[cur]
        segments.append({"from": prev, "to": cur, "edge": edge})
        cur = prev
    segments.reverse()
    return segments


def find_location_by_name(meta: dict[str, Any] | None, text: str) -> str:
    """从自由文本里找第一个被提到的地点（按名字或去后缀的短名）。"""
    meta = meta if isinstance(meta, dict) else {}
    text = str(text or "")
    best: tuple[int, str] = (0, "")
    for loc in meta.get("locations") or []:
        if not isinstance(loc, dict) or loc.get("placeholder"):
            continue
        name = _clean(loc.get("name"), 40)
        if not name:
            continue
        short = re.split(r"[·・s]", name)[0]
        for cand in (name, short):
            if len(cand) >= 2 and cand in text and len(cand) > best[0]:
                best = (len(cand), str(loc.get("id")))
    return best[1]


def reveal_seed(meta: dict[str, Any] | None, loc_id: str) -> list[str]:
    """开局可见的节点：当前地点节点 + 它的直接相邻节点。"""
    layers = infer_layers(meta)
    layer = next((x for x in layers if x["kind"] == "route"), layers[0] if layers else None)
    if not layer:
        return []
    node_by_loc = {n.get("loc_id"): n["id"] for n in layer["nodes"] if n.get("loc_id")}
    out: list[str] = []
    cur = node_by_loc.get(loc_id)
    if not cur:
        return []
    out.append(cur)
    id_to_loc = {n["id"]: n.get("loc_id") for n in layer["nodes"]}
    for edge in layer["edges"]:
        if edge["from"] == cur and id_to_loc.get(edge["to"]):
            out.append(edge["to"])
        elif edge["to"] == cur and id_to_loc.get(edge["from"]):
            out.append(edge["from"])
    return list(dict.fromkeys(out))


def reveal_for_text(meta: dict[str, Any] | None, text: str) -> list[str]:
    """文本里提到的地点名 → 对应路线图节点 id（用于逐步解锁）。"""
    loc_id = find_location_by_name(meta, text)
    if not loc_id:
        return []
    layers = infer_layers(meta, fill_defaults=False) or infer_layers(meta)
    for layer in layers:
        hit = next((n for n in layer["nodes"] if n.get("loc_id") == loc_id), None)
        if hit:
            return [hit["id"]]
    return []


def compose_meta_layers(base_meta: dict[str, Any], dlc_metas: list[dict[str, Any]] | None = None) -> None:
    """把 DLC 的图层叠加进 base_meta 的 map.layers（主书优先，主书无层时由 DLC 提供）。"""
    base_map = base_meta.setdefault("map", {}) if isinstance(base_meta, dict) else {}
    base_layers = normalize_layers(base_map.get("layers"))
    extra: list[dict[str, Any]] = []
    for meta in dlc_metas or []:
        if not isinstance(meta, dict):
            continue
        extra.extend(normalize_layers((meta.get("map") or {}).get("layers")))
    # 若主书没有手写层，先用主书推导出的层作底，再叠 DLC 层
    if not base_layers:
        base_layers = infer_layers(base_meta)
    base_layers = merge_layers(base_layers, extra)
    base_map["layers"] = base_layers
    if isinstance(base_meta, dict):
        base_meta["map"] = base_map


__all__ = [
    "DEFAULT_LAYER_KINDS", "EDGE_KIND_LABELS", "LAYER_KINDS", "LAYER_LABELS",
    "NODE_KIND_LABELS", "compose_meta_layers", "find_location_by_name", "infer_layers",
    "location_node_ids", "merge_layers", "neighbors", "normalize_edge", "normalize_layers",
    "normalize_node", "path_between", "reveal_for_text", "reveal_seed", "travel_graph",
]
