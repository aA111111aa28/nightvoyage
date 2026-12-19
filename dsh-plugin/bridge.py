"""spatial-memory DSH plugin bridge.

A JSON-lines bridge over stdio. The Node side of the plugin (index.js) owns the
DSH tool declarations and spawns this process once; every line in is one call:

    {"id": 1, "command": "remember", "args": {"text": "...", "world": "main"}}

and every line out is one reply:

    {"id": 1, "ok": true, "value": {...}}
    {"id": 1, "ok": false, "error": "..."}

Keeping the DSH-specific Node file thin lets the engine stay a plain Python
library while the plugin remains a zero-npm-dependency bundle.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path
from typing import Any

PLUGIN_VERSION = "1.0.0"
ROOT_SPACE = "root"
DEFAULT_VIEWER = "me"
DEFAULT_WORLD = "main"
MAX_TEXT = 4000
MAX_QUERY = 600
MAX_INSPECT = 100
_WORLD_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
_ENTITY_RE = re.compile(r"^[^\x00-\x1f/\\]{1,80}$")
_SPACE_PART_RE = re.compile(r"^[^\x00-\x1f/\\]{1,60}$")
_KIND_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]{0,31}$")
_MEMORY_ID_RE = re.compile(r"^m-(\d+)$")


class BridgeError(Exception):
    """A user-facing error; the Node tool shows the message as-is."""


def _json_default(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if hasattr(value, "value"):
        return value.value
    return str(value)


def terms_of(query: str) -> list[str]:
    """Keywords for optional post-filtering: words plus adjacent CJK bigrams."""
    out: list[str] = []
    for raw in re.split(r"[\s,，、;；/]+", query):
        token = raw.strip().lower()
        if not token:
            continue
        out.append(token)
        if len(token) > 3 and re.search(r"[\u4e00-\u9fff]", token):
            for i in range(len(token) - 1):
                out.append(token[i:i + 2])
    return list(dict.fromkeys(out))


class WorldSession:
    """One world: SQLite snapshot plus the two append-only JSONL journals."""

    def __init__(self, name: str, directory: Path) -> None:
        from spatial_memory import World
        from spatial_memory.persistence import SqliteStore

        self.name = name
        self.dir = directory
        self.dir.mkdir(parents=True, exist_ok=True)
        self.db = self.dir / "world.db"
        self.events = self.dir / "events.jsonl"
        self.memories = self.dir / "memories.jsonl"
        self.scaffold_path = self.dir / "scaffold.json"
        self.World = World
        self.SqliteStore = SqliteStore
        self.world = self._open()

    # ---------- open / rebuild ----------
    def _load_snapshot(self):
        try:
            store = self.SqliteStore(self.db, self.events, self.memories)
            try:
                world = store.load_world()
            finally:
                store.close()
        except Exception:  # noqa: BLE001 - corrupt SQLite -> rebuild below
            return None
        # A snapshot with no spaces cannot host anything. If journals exist,
        # the snapshot is most likely a failed or partial write.
        if len(world.spaces) == 0 and (
            self.events.exists() or self.scaffold_path.exists()
        ):
            return None
        return world

    def _quarantine_db(self) -> None:
        stamp = int(time.time())
        target = self.dir / f"world.db.corrupt-{stamp}"
        gc.collect()  # release a failed sqlite connection held by a traceback
        last_error: Exception | None = None
        for _ in range(40):
            try:
                self.db.rename(target)
                last_error = None
                break
            except FileNotFoundError:
                last_error = None
                break
            except OSError as exc:  # Windows may keep the file locked briefly
                last_error = exc
                gc.collect()
                time.sleep(0.05)
        if last_error is not None:
            raise BridgeError(
                "database is corrupt and busy; close other processes using "
                f"{self.db} and retry: {last_error}"
            )
        # WAL/SHM sidecars belong to the quarantined snapshot; leaving them
        # behind would poison the fresh database created by the rebuild.
        for suffix in ("-wal", "-shm"):
            side = self.dir / ("world.db" + suffix)
            if side.exists():
                try:
                    side.rename(self.dir / (target.name + suffix))
                except OSError:
                    pass

    def _open(self):
        world = None
        if self.db.exists():
            world = self._load_snapshot()
        if world is None:
            if self.db.exists():
                # set the broken snapshot aside; JSONL stays the source of truth
                self._quarantine_db()
            else:
                # stale WAL/SHM without a main db would poison a fresh file
                for suffix in ("-wal", "-shm"):
                    side = self.dir / ("world.db" + suffix)
                    if side.exists():
                        try:
                            side.unlink()
                        except OSError:
                            pass
            world = self._rebuild()
        self._ensure_base(world)
        return world

    def _new_world(self):
        world = self.World()
        return world

    def _ensure_base(self, world) -> None:
        from spatial_memory import EntityType

        if ROOT_SPACE not in world.spaces:
            world.add_space(ROOT_SPACE, None, z_interval=[0.0, 3.0])
        if DEFAULT_VIEWER not in world.entities:
            world.spawn(
                DEFAULT_VIEWER,
                EntityType.CHARACTER,
                ROOT_SPACE,
                visibility=True,
            )

    def build_scaffold(self, world) -> dict[str, Any]:
        return {
            "version": 1,
            "plugin": PLUGIN_VERSION,
            "spaces": [s.model_dump(mode="json") for s in world.spaces.all()],
            "entities": [e.model_dump(mode="json") for e in world.entities.all()],
            # MemoryJournal is append-only by id and therefore never records a
            # tombstone flip. The scaffold is rewritten on every mutation, so it
            # carries the current tombstone set for rebuilds.
            "tombstones": [
                n.id for n in world.memory.all() if n.is_tombstone
            ],
        }

    def _write_scaffold(self, world) -> None:
        data = self.build_scaffold(world)
        tmp = self.scaffold_path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        os.replace(tmp, self.scaffold_path)

    def _apply_scaffold(self, world, data: dict[str, Any]) -> None:
        from spatial_memory import Entity, Space

        for raw in data.get("spaces", []):
            try:
                world.spaces.add(Space.model_validate(raw))
            except Exception:  # noqa: BLE001 - skip a malformed slab
                continue
        for raw in data.get("entities", []):
            try:
                world.entities.add(Entity.model_validate(raw))
            except Exception:  # noqa: BLE001
                continue

    def _rebuild(self):
        from spatial_memory.persistence import SqliteStore

        world = self._new_world()
        tombstones: list[str] = []
        if self.scaffold_path.exists():
            try:
                data = json.loads(self.scaffold_path.read_text(encoding="utf-8"))
                self._apply_scaffold(world, data)
                tombstones = [str(x) for x in data.get("tombstones", [])]
            except Exception:  # noqa: BLE001 - fall back to bare base world
                pass
        self._ensure_base(world)
        if self.events.exists() or self.memories.exists():
            try:
                SqliteStore.replay_jsonl(world, self.events, self.memories)
            except Exception:  # noqa: BLE001 - partially readable journals still use what loaded
                pass
        for mid in tombstones:
            if mid in world.memory:
                world.memory.tombstone(mid)
        self._ensure_base(world)
        # Snapshot only (journals already hold the truth) so a later save does
        # not append the replayed events a second time.
        try:
            store = SqliteStore(self.db)
            try:
                store.save_world(world)
            finally:
                store.close()
            self._write_scaffold(world)
        except Exception as exc:  # noqa: BLE001 - surface a failed rebuild
            raise BridgeError(f"failed to rebuild world database: {exc}") from exc
        return world

    # ---------- save ----------
    def save(self) -> dict[str, int]:
        self._write_scaffold(self.world)
        store = self.SqliteStore(self.db, self.events, self.memories)
        try:
            counts = store.save_world(self.world)
        finally:
            store.close()
        return counts

    # ---------- helpers ----------
    def ensure_space(self, spec: str | None) -> str:
        """Create a space path like "project/alpha" under root. Returns its id."""
        raw = (spec or ROOT_SPACE).strip().strip("/")
        if raw in ("", ROOT_SPACE):
            return ROOT_SPACE
        parts = [p.strip() for p in raw.split("/") if p.strip()]
        parent = ROOT_SPACE
        built: list[str] = []
        for part in parts:
            if part == ROOT_SPACE and not built:
                continue
            if not _SPACE_PART_RE.match(part):
                raise BridgeError(
                    "invalid space segment: " + repr(part)
                )
            built.append(part)
            sid = "/".join(built)
            if sid not in self.world.spaces:
                self.world.add_space(
                    sid, parent, z_interval=[0.0, 3.0]
                )
            parent = sid
        return parent

    def ensure_entity(self, entity_id: str | None, space_id: str = ROOT_SPACE) -> str:
        from spatial_memory import EntityType

        eid = (entity_id or "").strip()
        if not eid:
            raise BridgeError("entity id must not be empty")
        if not _ENTITY_RE.match(eid):
            raise BridgeError(
                "invalid entity id (1-80 chars, no slash or control chars)"
            )
        if eid not in self.world.entities:
            if space_id not in self.world.spaces:
                self.ensure_space(space_id)
            self.world.spawn(
                eid,
                EntityType.CHARACTER,
                space_id,
                visibility=True,
            )
        return eid

    def next_memory_id(self) -> str:
        best = 0
        for node in self.world.memory.all():
            m = _MEMORY_ID_RE.match(node.id)
            if m:
                best = max(best, int(m.group(1)))
        return f"m-{best + 1:06d}"

    def _space_exists(self, space_id: str) -> bool:
        return space_id in self.world.spaces

    def _session_summary(self) -> dict[str, Any]:
        nodes = self.world.memory.all()
        active = sum(1 for n in nodes if not n.is_tombstone)
        return {
            "world": self.name,
            "tick": self.world.tick,
            "spaces": len(self.world.spaces),
            "entities": len(self.world.entities),
            "events": len(self.world.events),
            "memories": active,
            "tombstones": len(nodes) - active,
            "edges": len(self.world.graph),
        }


class Bridge:
    def __init__(self, engine_path: str, data_dir: str) -> None:
        self.engine_path = str(Path(engine_path).resolve())
        self.data_dir = Path(data_dir).expanduser().resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if self.engine_path not in sys.path:
            sys.path.insert(0, self.engine_path)
        self.sessions: dict[str, WorldSession] = {}

    def _session(self, world_name: Any) -> WorldSession:
        name = str(world_name or DEFAULT_WORLD).strip()
        if not _WORLD_RE.match(name):
            raise BridgeError(
                "invalid world name (letters/digits/_/-, 1-40 chars)"
            )
        if name not in self.sessions:
            self.sessions[name] = WorldSession(name, self.data_dir / name)
        return self.sessions[name]

    # ---------- commands ----------
    def status(self, args: dict[str, Any]) -> dict[str, Any]:
        session = self._session(args.get("world"))
        summary = session._session_summary()
        summary.update(
            {
                "plugin_version": PLUGIN_VERSION,
                "engine_path": self.engine_path,
                "data_dir": str(self.data_dir),
                "python": sys.version.split()[0],
                "world_dir": str(session.dir),
            }
        )
        return summary

    def remember(self, args: dict[str, Any]) -> dict[str, Any]:
        from spatial_memory import ActionType

        session = self._session(args.get("world"))
        world = session.world
        text = args.get("text")
        if not isinstance(text, str) or not text.strip():
            raise BridgeError("text is required")
        text = text.strip()
        if len(text) > MAX_TEXT:
            raise BridgeError(f"text too long (max {MAX_TEXT} chars)")
        owner = session.ensure_entity(str(args.get("owner") or DEFAULT_VIEWER))
        subject_raw = args.get("subject")
        subject = (
            session.ensure_entity(str(subject_raw))
            if subject_raw not in (None, "")
            else None
        )
        space = session.ensure_space(args.get("space"))
        kind = str(args.get("relation_kind") or "trust").strip()
        if not _KIND_RE.match(kind):
            raise BridgeError("invalid relation_kind")
        importance = _number(args.get("importance"), "importance", 0.0, 1.0, 1.0)
        prominence = _number(args.get("prominence"), "prominence", 0.0, 1.0, 1.0)
        cause_ids = args.get("cause_ids") or []
        if not isinstance(cause_ids, list) or any(
            not isinstance(c, str) or not c for c in cause_ids
        ):
            raise BridgeError("cause_ids must be an array of event ids")
        for cid in cause_ids:
            if cid not in world.events:
                raise BridgeError(f"unknown cause event: {cid}")
        tick = world.tick + 1
        event = world.perform(
            ActionType.INTERACT,
            actor_id=owner,
            target_id=subject,
            cause_ids=cause_ids,
            payload={
                "kind": "spatial.remember",
                "text": text,
                "space": space,
                "relation_kind": kind,
            },
            tick=tick,
        )
        node_id = session.next_memory_id()
        node = world.remember(
            node_id,
            owner,
            space,
            event_id=event.event_id,
            summary=text,
            prominence=prominence,
            importance=importance,
            relation_kind=kind,
            subject_id=subject,
        )
        session.save()
        return {
            "id": node.id,
            "text": node.summary,
            "owner": node.owner_id,
            "subject": node.subject_id,
            "space": node.space_id,
            "tick": node.tick,
            "event_id": node.event_id,
            "importance": node.importance,
            "prominence": node.prominence,
            "relation_kind": node.relation_kind,
        }

    def recall(self, args: dict[str, Any]) -> dict[str, Any]:
        session = self._session(args.get("world"))
        world = session.world
        viewer = str(args.get("viewer") or DEFAULT_VIEWER).strip()
        if viewer not in world.entities:
            raise BridgeError(
                f"unknown viewer entity: {viewer!r} (use owner=... or leave it as me)"
            )
        space = str(args.get("space") or ROOT_SPACE).strip()
        if space != ROOT_SPACE and space not in world.spaces:
            raise BridgeError(f"unknown space: {space!r}")
        query = str(args.get("query") or "").strip()
        if len(query) > MAX_QUERY:
            raise BridgeError(f"query too long (max {MAX_QUERY} chars)")
        limit = int(_number(args.get("limit"), "limit", 1, 50, 8))
        min_weight = _number(args.get("min_weight"), "min_weight", 0.0, 10.0, 0.0)
        min_score = _number(args.get("min_score"), "min_score", 0.0, 10.0, 0.0)
        include_hidden = bool(args.get("include_hidden", False))
        audit_mode = bool(args.get("audit_mode", False))
        materialize = bool(args.get("materialize", False))
        depth = args.get("causality_depth")
        if depth is not None:
            depth = int(_number(depth, "causality_depth", 0, 8, 0))
        owner_filter = args.get("owner")
        subject_filter = args.get("subject")
        rows = world.retrieve(
            viewer,
            space_id=space,
            causality_depth=depth,
            min_weight=min_weight,
            min_score=min_score,
            include_hidden=include_hidden,
            limit=None,
            materialize=materialize,
            audit_mode=audit_mode,
        )
        stats = dict(getattr(world.memory, "last_stats", {}) or {})
        wanted = terms_of(query) if query else []
        scored: list[tuple[float, int, dict[str, Any]]] = []
        for row in rows:
            node = row["memory"]
            if owner_filter and node.owner_id != str(owner_filter):
                continue
            if subject_filter and node.subject_id != str(subject_filter):
                continue
            text = node.summary
            owner_entity = (
                world.entities.get(node.owner_id)
                if node.owner_id in world.entities
                else None
            )
            if owner_entity is not None:
                body = str(owner_entity.state.get("body", "") or "")
                if body:
                    text += " " + body
            haystack = text.lower()
            matches = sum(haystack.count(term) for term in wanted) if wanted else 0
            if wanted and matches < 1:
                continue
            scored.append(
                (float(row["score"]) + 0.08 * matches, matches, row)
            )
        fallback = False
        if wanted and not scored and rows:
            # Same behaviour as scripts/recall.py: never answer "nothing" when
            # the engine has memories; show the best general scores instead.
            # With no candidate rows there is nothing to fall back to, so the
            # fallback flag stays false (an honest empty result).
            fallback = True
            scored = [(float(r["score"]), 0, r) for r in rows]
        scored.sort(key=lambda t: t[0], reverse=True)
        chosen = scored[:limit]
        items = []
        for score, matches, row in chosen:
            node = row["memory"]
            items.append(
                {
                    "id": node.id,
                    "text": node.summary,
                    "score": round(score, 4),
                    "base_score": round(float(row["score"]), 4),
                    "weight": round(float(row["relation_weight"]), 3),
                    "depth": int(row["cause_depth"]),
                    "matches": matches,
                    "owner": node.owner_id,
                    "subject": node.subject_id,
                    "space": node.space_id,
                    "tick": node.tick,
                    "event_id": node.event_id,
                    "tombstone": bool(node.is_tombstone),
                }
            )
        if materialize:
            try:
                session.save()
            except Exception:  # noqa: BLE001 - retrieval result still valid
                pass
        stats["returned"] = len(items)
        stats["query_hits"] = sum(1 for item in items if item["matches"] > 0)
        return {
            "viewer": viewer,
            "space": space,
            "query": query,
            "fallback": fallback,
            "items": items,
            "stats": stats,
        }

    def relate(self, args: dict[str, Any]) -> dict[str, Any]:
        from spatial_memory import ActionType

        session = self._session(args.get("world"))
        world = session.world
        source = session.ensure_entity(str(args.get("from") or ""))
        target = session.ensure_entity(str(args.get("to") or ""))
        if source == target:
            raise BridgeError("from and to must be different entities")
        kind = str(args.get("kind") or "trust").strip()
        if not _KIND_RE.match(kind):
            raise BridgeError("invalid relation kind")
        space = session.ensure_space(args.get("space"))
        absolute = bool(args.get("absolute", False))
        sides: dict[str, Any] = {}
        for key in ("ab", "ba"):
            if args.get(key) is None:
                continue
            value = _number(
                args.get(key), key, 0.0 if absolute else -10.0, 10.0, 0.0
            )
            sides[key] = {"set": value} if absolute else value
        if not sides:
            raise BridgeError("at least one of ab / ba is required")
        tick = world.tick + 1
        event = world.perform(
            ActionType.INTERACT,
            actor_id=source,
            target_id=target,
            relations={kind: sides},
            payload={
                "kind": "spatial.relate",
                "note": str(args.get("note") or ""),
                "space": space,
            },
            tick=tick,
        )
        pair = world.graph.get(source, target, kind)
        session.save()
        return {
            "from": source,
            "to": target,
            "kind": kind,
            "from_to": round(pair.ab, 4),
            "to_from": round(pair.ba, 4),
            "tick": tick,
            "event_id": event.event_id,
            "absolute": absolute,
        }

    def forget(self, args: dict[str, Any]) -> dict[str, Any]:
        from spatial_memory import ActionType

        session = self._session(args.get("world"))
        world = session.world
        mid = str(args.get("id") or "").strip()
        if not mid:
            raise BridgeError("id is required")
        if mid not in world.memory:
            raise BridgeError(f"unknown memory: {mid!r}")
        node = world.memory.get(mid)
        if node.is_tombstone:
            return {
                "id": mid,
                "tombstone": True,
                "already": True,
                "event_id": None,
            }
        tick = world.tick + 1
        event = world.perform(
            ActionType.INTERACT,
            actor_id=node.owner_id,
            target_id=node.subject_id,
            payload={
                "kind": "spatial.forget",
                "memory_id": mid,
                "reason": str(args.get("reason") or ""),
            },
            tick=tick,
        )
        world.memory.tombstone(mid)
        session.save()
        return {
            "id": mid,
            "tombstone": True,
            "already": False,
            "event_id": event.event_id,
        }

    def inspect(self, args: dict[str, Any]) -> dict[str, Any]:
        session = self._session(args.get("world"))
        world = session.world
        view = str(args.get("view") or "overview").strip()
        limit = int(_number(args.get("limit"), "limit", 1, MAX_INSPECT, 20))
        include_tombstone = bool(args.get("include_tombstone", False))
        target_id = str(args.get("id") or "").strip() or None
        space = str(args.get("space") or "").strip() or None
        if view == "overview":
            summary = session._session_summary()
            summary.update(
                {
                    "view": "overview",
                    "plugin_version": PLUGIN_VERSION,
                    "engine_path": self.engine_path,
                    "data_dir": str(self.data_dir),
                    "python": sys.version.split()[0],
                    "last_stats": dict(getattr(world.memory, "last_stats", {}) or {}),
                }
            )
            return summary
        if view == "spaces":
            children: dict[str, list[str]] = {}
            for sp in world.spaces.all():
                if sp.parent_id:
                    children.setdefault(sp.parent_id, []).append(sp.id)
            return {
                "view": "spaces",
                "items": [
                    {
                        "id": sp.id,
                        "parent": sp.parent_id,
                        "children": sorted(children.get(sp.id, [])),
                    }
                    for sp in world.spaces.all()
                ],
                "total": len(world.spaces),
            }
        if view == "entities":
            items = []
            for ent in world.entities.all():
                pos = ent.local_transform
                items.append(
                    {
                        "id": ent.id,
                        "type": ent.entity_type.value,
                        "space": ent.space_id,
                        "visibility": bool(ent.visibility),
                        "state": dict(ent.state),
                        "attributes": dict(ent.attributes),
                        "position": {
                            "x": pos.origin.x,
                            "y": pos.origin.y,
                            "z": pos.origin.z,
                            "yaw": pos.yaw,
                        },
                    }
                )
            items.sort(key=lambda x: x["id"])
            return {"view": "entities", "items": items[:limit], "total": len(items)}
        if view == "relations":
            items = []
            for edge in world.graph.all():
                items.append(
                    {
                        "a": edge.source_id,
                        "b": edge.target_id,
                        "relations": {
                            k: {"ab": round(v.ab, 4), "ba": round(v.ba, 4)}
                            for k, v in edge.relations.items()
                        },
                        "created_tick": edge.created_tick,
                        "updated_tick": edge.updated_tick,
                    }
                )
            items.sort(key=lambda x: (x["a"], x["b"]))
            return {"view": "relations", "items": items[:limit], "total": len(items)}
        if view == "events":
            if target_id:
                if target_id not in world.events:
                    raise BridgeError(f"unknown event: {target_id!r}")
                ev = world.events.get(target_id)
                return {
                    "view": "events",
                    "items": [_event_dict(ev)],
                    "total": 1,
                }
            events = list(world.events.all())
            events.sort(
                key=lambda e: (
                    e.tick,
                    int(e.event_id.rsplit("-", 1)[-1])
                    if e.event_id.rsplit("-", 1)[-1].isdigit()
                    else 0,
                ),
                reverse=True,
            )
            return {
                "view": "events",
                "items": [_event_dict(e) for e in events[:limit]],
                "total": len(events),
            }
        if view in ("memories", "audit"):
            if target_id:
                if target_id not in world.memory:
                    raise BridgeError(f"unknown memory: {target_id!r}")
                node = world.memory.get(target_id)
                return {
                    "view": view,
                    "items": [_memory_dict(node)],
                    "total": 1,
                }
            if view == "audit":
                rows = world.audit(
                    space_id=space,
                    include_tombstone=include_tombstone,
                )
                return {
                    "view": "audit",
                    "items": rows[:limit],
                    "total": len(rows),
                }
            nodes = list(world.memory.all())
            if space and space != ROOT_SPACE:
                if space not in world.spaces:
                    raise BridgeError(f"unknown space: {space!r}")
                allowed = set(world.spaces.subtree(space))
                nodes = [n for n in nodes if n.space_id in allowed]
            if not include_tombstone:
                nodes = [n for n in nodes if not n.is_tombstone]
            nodes.sort(key=lambda n: (n.tick, n.id), reverse=True)
            return {
                "view": "memories",
                "items": [_memory_dict(n) for n in nodes[:limit]],
                "total": len(nodes),
            }
        if view == "state":
            if not target_id:
                raise BridgeError("view=state requires id=<event_id>")
            if target_id not in world.events:
                raise BridgeError(f"unknown event: {target_id!r}")
            ev = world.events.get(target_id)
            return {
                "view": "state",
                "event": _event_dict(ev),
                "state": world.state_at(target_id),
            }
        raise BridgeError(
            "unknown view (use overview|spaces|entities|relations|events|memories|audit|state)"
        )

    def dispatch(self, command: str, args: dict[str, Any]) -> Any:
        if command == "ping":
            return {
                "pong": True,
                "plugin_version": PLUGIN_VERSION,
                "engine_path": self.engine_path,
                "data_dir": str(self.data_dir),
                "python": sys.version.split()[0],
            }
        handlers = {
            "status": self.status,
            "remember": self.remember,
            "recall": self.recall,
            "relate": self.relate,
            "inspect": self.inspect,
            "forget": self.forget,
        }
        handler = handlers.get(command)
        if handler is None:
            raise BridgeError(f"unknown command: {command!r}")
        return handler(args)


def _number(
    value: Any, name: str, minimum: float, maximum: float, default: float
) -> float:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        if isinstance(value, str) and value.strip() != "":
            try:
                value = float(value)
            except ValueError:
                raise BridgeError(f"{name} must be a number") from None
        else:
            raise BridgeError(f"{name} must be a number")
    number = float(value)
    if not (number == number) or number in (float("inf"), float("-inf")):
        raise BridgeError(f"{name} must be finite")
    if number < minimum or number > maximum:
        raise BridgeError(f"{name} must be between {minimum} and {maximum}")
    return number


def _event_dict(ev: Any) -> dict[str, Any]:
    return {
        "event_id": ev.event_id,
        "tick": ev.tick,
        "action": ev.action_type.value,
        "actor": ev.actor_id,
        "target": ev.target_id,
        "cause_ids": list(ev.cause_ids),
        "relations": ev.relations,
        "payload": ev.payload,
        "effects": [
            {
                "target": e.target_id,
                "before": e.before,
                "after": e.after,
            }
            for e in ev.effects
        ],
    }


def _memory_dict(node: Any) -> dict[str, Any]:
    return {
        "id": node.id,
        "text": node.summary,
        "owner": node.owner_id,
        "subject": node.subject_id,
        "space": node.space_id,
        "tick": node.tick,
        "event_id": node.event_id,
        "cause_depth": node.cause_depth,
        "prominence": round(node.prominence, 4),
        "importance": round(node.importance, 4),
        "kind": node.relation_kind,
        "tombstone": bool(node.is_tombstone),
        "extra": node.extra,
    }


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        sys.stderr.reconfigure(encoding="utf-8", newline="\n")
    except Exception:  # noqa: BLE001
        pass
    parser = argparse.ArgumentParser(description="spatial-memory DSH bridge")
    parser.add_argument("--engine", required=True, help="directory containing spatial_memory/")
    parser.add_argument("--data", required=True, help="directory for per-world data")
    ns = parser.parse_args(argv)
    try:
        bridge = Bridge(ns.engine, ns.data)
    except Exception as exc:  # noqa: BLE001
        print(f"bridge failed to start: {exc}", file=sys.stderr, flush=True)
        traceback.print_exc()
        return 2
    print(
        json.dumps(
            {"ready": True, "plugin_version": PLUGIN_VERSION},
            ensure_ascii=False,
        ),
        flush=True,
    )
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        req_id: Any = None
        try:
            req = json.loads(line)
            if not isinstance(req, dict):
                raise BridgeError("request must be a JSON object")
            req_id = req.get("id")
            command = str(req.get("command") or req.get("tool") or req.get("op") or "")
            args = req.get("args") or {}
            if not isinstance(args, dict):
                raise BridgeError("args must be an object")
            value = bridge.dispatch(command, args)
            out = {"id": req_id, "ok": True, "value": value}
        except BridgeError as exc:
            out = {"id": req_id, "ok": False, "error": str(exc)}
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc(file=sys.stderr)
            out = {
                "id": req_id,
                "ok": False,
                "error": f"{type(exc).__name__}: {exc}",
            }
        try:
            sys.stdout.write(
                json.dumps(out, ensure_ascii=False, default=_json_default) + "\n"
            )
            sys.stdout.flush()
        except BrokenPipeError:
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
