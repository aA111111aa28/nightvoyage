"""持久化：SQLite 存快照索引 + JSONL 追加存事件流。

架构师第三轮指令的红线：
- 事件流**只用 JSONL 追加**，绝对不要用数据库去 UPDATE 事件流；
- SQLite 里的事件表只做 INSERT OR IGNORE（幂等追加），永远不更新行；
- 其余（空间 / 实体 / 记忆 / 关系）都是可重建的派生数据，允许 upsert。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .entities import Entity, EntityStore, EntityType
from .geometry import LocalTransform, Vec3
from .events import Event
from .graph import DirectionalWeights, Edge
from .memory import MemoryNode
from .spaces import Space, SpaceTree, TopologyType
from .world import World

SCHEMA = """
CREATE TABLE IF NOT EXISTS spaces (
    id TEXT PRIMARY KEY,
    parent_id TEXT,
    topology_type TEXT NOT NULL,
    ox REAL NOT NULL, oy REAL NOT NULL, oz REAL NOT NULL, yaw REAL NOT NULL,
    z_min REAL NOT NULL, z_max REAL NOT NULL,
    passability TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS entities (
    id TEXT PRIMARY KEY,
    entity_type TEXT NOT NULL,
    attributes TEXT NOT NULL,
    state TEXT NOT NULL,
    space_id TEXT NOT NULL,
    ox REAL NOT NULL, oy REAL NOT NULL, oz REAL NOT NULL, yaw REAL NOT NULL,
    visibility INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    tick INTEGER NOT NULL,
    ts REAL NOT NULL,
    action_type TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    target_id TEXT,
    cause_ids TEXT NOT NULL,
    effects TEXT NOT NULL,
    relations TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_tick ON events(tick);
CREATE TABLE IF NOT EXISTS memory (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    subject_id TEXT,
    space_id TEXT NOT NULL,
    event_id TEXT,
    summary TEXT NOT NULL,
    cause_ids TEXT NOT NULL,
    cause_depth INTEGER NOT NULL,
    prominence REAL NOT NULL,
    importance REAL NOT NULL,
    tick INTEGER NOT NULL,
    relation_kind TEXT NOT NULL,
    is_tombstone INTEGER NOT NULL,
    extra TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memory_space ON memory(space_id);
CREATE INDEX IF NOT EXISTS idx_memory_owner_subject ON memory(owner_id, subject_id);
CREATE TABLE IF NOT EXISTS edges (
    a TEXT NOT NULL,
    b TEXT NOT NULL,
    kind TEXT NOT NULL,
    ab REAL NOT NULL,
    ba REAL NOT NULL,
    created_tick INTEGER NOT NULL,
    updated_tick INTEGER NOT NULL,
    PRIMARY KEY (a, b, kind)
);
CREATE INDEX IF NOT EXISTS idx_edges_subject_kind ON edges(a, kind, ab DESC);
"""


class JsonlEventSink:
    """事件流的唯一写入通道：只追加，不修改。"""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, events: Iterable[Event]) -> int:
        written = 0
        with self.path.open("a", encoding="utf-8") as fh:
            for event in events:
                fh.write(json.dumps(event.model_dump(mode="json"), ensure_ascii=False) + "\n")
                written += 1
        return written

    def read_all(self) -> list[Event]:
        if not self.path.exists():
            return []
        out: list[Event] = []
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(Event.model_validate(json.loads(line)))
        return out

    def count(self) -> int:
        if not self.path.exists():
            return 0
        with self.path.open("r", encoding="utf-8") as fh:
            return sum(1 for line in fh if line.strip())


class MemoryJournal:
    """记忆节点的追加式流水：同一 id 可追加更新，read_all 以最后一版为准。

    新记忆、编辑、固定、归档、墓碑都会落成一行；未变化的节点不会重复写。
    这样 SQLite 损坏时，从 memories.jsonl 重建也能拿回工作台状态。
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fingerprints: dict[str, str] = {}
        self._loaded = False

    @staticmethod
    def _fingerprint(node: MemoryNode) -> str:
        return json.dumps(node.model_dump(mode="json"), ensure_ascii=False, sort_keys=True)

    def _load_state(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if not self.path.exists():
            return
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    mid = str(data.get("id", ""))
                except (json.JSONDecodeError, AttributeError):
                    continue
                if mid:
                    self._fingerprints[mid] = json.dumps(
                        data, ensure_ascii=False, sort_keys=True
                    )

    def append(self, nodes: Iterable[MemoryNode]) -> int:
        self._load_state()
        written = 0
        with self.path.open("a", encoding="utf-8") as fh:
            for node in nodes:
                fp = self._fingerprint(node)
                if self._fingerprints.get(node.id) == fp:
                    continue
                fh.write(json.dumps(node.model_dump(mode="json"), ensure_ascii=False) + "\n")
                self._fingerprints[node.id] = fp
                written += 1
        return written

    def read_all(self) -> list[MemoryNode]:
        if not self.path.exists():
            return []
        out: dict[str, MemoryNode] = {}
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    node = MemoryNode.model_validate(json.loads(line))
                except Exception:  # noqa: BLE001 - 单行损坏不拖垮整本流水
                    continue
                out[node.id] = node  # 后写覆盖先写，位置保持首次出现
        return list(out.values())

    def count(self) -> int:
        self._load_state()
        return len(self._fingerprints)


class SqliteStore:
    """SQLite 快照 + 两本 JSONL 真源（事件 / 记忆）；两处都开时，JSONL 是真源，SQLite 是索引。"""

    def __init__(
        self,
        db_path: str | Path,
        events_path: str | Path | None = None,
        memories_path: str | Path | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.events = JsonlEventSink(events_path) if events_path else None
        self.memories = MemoryJournal(memories_path) if memories_path else None
        # Streamlit 等宿主会在不同线程重跑脚本，连接必须允许跨线程复用。
        # 长跑与快速连点时，WAL + busy_timeout 能避免 database is locked；
        # synchronous=NORMAL 在 WAL 下兼顾安全与写入速度。
        self._conn = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # ---------- 写 ----------
    def save_world(self, world: World) -> dict[str, int]:
        cur = self._conn.cursor()
        for space in world.spaces.all():
            cur.execute(
                "INSERT OR REPLACE INTO spaces VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    space.id, space.parent_id, space.topology_type.value,
                    space.local_transform.origin.x, space.local_transform.origin.y,
                    space.local_transform.origin.z, space.local_transform.yaw,
                    space.z_interval[0], space.z_interval[1],
                    json.dumps(space.passability, ensure_ascii=False),
                ),
            )
        entity_rows = 0
        for entity in world.entities.all():
            cur.execute(
                "INSERT OR REPLACE INTO entities VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    entity.id, entity.entity_type.value,
                    json.dumps(entity.attributes, ensure_ascii=False),
                    json.dumps(entity.state, ensure_ascii=False),
                    entity.space_id,
                    entity.local_transform.origin.x, entity.local_transform.origin.y,
                    entity.local_transform.origin.z, entity.local_transform.yaw,
                    int(entity.visibility),
                ),
            )
            entity_rows += 1
        memory_rows = 0
        for node in world.memory.all():
            cur.execute(
                "INSERT OR REPLACE INTO memory VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    node.id, node.owner_id, node.subject_id, node.space_id, node.event_id,
                    node.summary, json.dumps(node.cause_ids), node.cause_depth,
                    node.prominence, node.importance, node.tick, node.relation_kind,
                    int(node.is_tombstone), json.dumps(node.extra, ensure_ascii=False),
                ),
            )
            memory_rows += 1
        edge_rows = 0
        for edge in world.graph.all():
            for kind, pair in edge.relations.items():
                cur.execute(
                    "INSERT OR REPLACE INTO edges VALUES (?,?,?,?,?,?,?)",
                    (edge.source_id, edge.target_id, kind, pair.ab, pair.ba,
                     edge.created_tick, edge.updated_tick),
                )
                edge_rows += 1
        # 事件：只 INSERT OR IGNORE，绝不 UPDATE（事件溯源红线）
        # 先记下库里已有的事件 id，否则插入后现算会把本批也当成"已存在"，JSONL 永远不追加
        existing_ids = self._existing_event_ids()
        # executemany 批量插入：10 万事件从 13s 降到 1s 级别，仍是 INSERT OR IGNORE（不 UPDATE）
        rows = [
            (
                event.event_id, event.tick, event.ts, event.action_type.value,
                event.actor_id, event.target_id,
                json.dumps(list(event.cause_ids)),
                json.dumps([e.model_dump(mode="json") for e in event.effects], ensure_ascii=False),
                json.dumps(event.relations, ensure_ascii=False, default=str),
                json.dumps(event.payload, ensure_ascii=False),
            )
            for event in world.events.all()
        ]
        event_rows = 0
        if rows:
            cur.executemany(
                "INSERT OR IGNORE INTO events "
                "(event_id,tick,ts,action_type,actor_id,target_id,cause_ids,effects,relations,payload) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                rows,
            )
            event_rows = cur.rowcount if cur.rowcount > 0 else 0
        self._conn.commit()
        appended = 0
        if self.events is not None:
            # JSONL 只追加"库里还没有的"事件，保持幂等
            fresh = [e for e in world.events.all() if e.event_id not in existing_ids]
            appended = self.events.append(fresh)
        memory_journal = 0
        if self.memories is not None:
            # 记忆流水同样只追加；它是「SQLite 挂了也能重建」的第二本真源
            memory_journal = self.memories.append(world.memory.all())
        return {
            "spaces": len(world.spaces.all()),
            "entities": entity_rows,
            "memory": memory_rows,
            "edges": edge_rows,
            "events_new": event_rows,
            "jsonl_appended": appended,
            "memory_journal": memory_journal,
        }

    @staticmethod
    def replay_jsonl(
        world: World,
        events_path: str | Path,
        memories_path: str | Path | None = None,
    ) -> dict[str, int]:
        """把两本 JSONL 全量重放回一个世界对象（不读写 SQLite）。

        事件按文件顺序置入日志，再按 perform() 的同样顺序把效果落地：
        状态补丁 → MOVE 的空间/局部坐标 → 关系权重。记忆流水逐行回灌。
        tick 取全部事件的最大值，保证时间线不倒退。
        """
        events = JsonlEventSink(events_path).read_all()
        watched = 0
        skipped = 0
        seen: set[str] = set()
        for event in events:
            if event.event_id in seen:
                skipped += 1
                continue
            seen.add(event.event_id)
            try:
                world.events.append(event)
            except ValueError:  # 前因缺失（JSONL 被手工截断）→ 跳过该条，不中断重建
                skipped += 1
                continue
            for effect in event.effects:
                if effect.target_id in world.entities:
                    world.entities.patch_state(effect.target_id, effect.after)
            if event.action_type.value == "MOVE":
                to_space = event.payload.get("to_space")
                to_local = event.payload.get("to_local")
                if to_space in world.spaces and event.actor_id in world.entities:
                    try:
                        local = (
                            LocalTransform.model_validate(to_local)
                            if isinstance(to_local, dict)
                            else world.entities.get(event.actor_id).local_transform
                        )
                        world.entities.move(event.actor_id, to_space, local)
                    except Exception:  # noqa: BLE001 - 单条坏载荷不影响其余事件
                        skipped += 1
            world._apply_relations(event)  # noqa: SLF001 - 与 perform 的落库顺序保持一致
            world.tick = max(world.tick, event.tick)
            tail = event.event_id.rsplit("-", 1)[-1]
            if tail.isdigit():
                world._seq = max(world._seq, int(tail))  # noqa: SLF001
            watched += 1
        nodes = 0
        if memories_path is not None:
            for node in MemoryJournal(memories_path).read_all():
                world.memory.add(node)
                nodes += 1
        return {"events": watched, "memories": nodes, "skipped": skipped}

    def _existing_event_ids(self) -> set[str]:
        cur = self._conn.execute("SELECT event_id FROM events")
        return {row[0] for row in cur.fetchall()}

    # ---------- 读 ----------
    def load_world(self) -> World:
        world = World()
        rows = self._conn.execute(
            "SELECT id,parent_id,topology_type,ox,oy,oz,yaw,z_min,z_max,passability "
            "FROM spaces ORDER BY rowid"
        ).fetchall()
        pending = list(rows)
        while pending:  # 父空间可能排在子空间之后，按「父已存在」分批插入
            rest = []
            for (sid, parent, topo, ox, oy, oz, yaw, zmin, zmax, passability) in pending:
                if parent is not None and parent not in world.spaces:
                    rest.append((sid, parent, topo, ox, oy, oz, yaw, zmin, zmax, passability))
                    continue
                world.spaces.add(Space(
                    id=sid, parent_id=parent, topology_type=TopologyType(topo),
                    local_transform=LocalTransform(
                        origin=Vec3(x=ox, y=oy, z=oz), yaw=yaw),
                    z_interval=[zmin, zmax],
                    passability=json.loads(passability),
                ))
            if len(rest) == len(pending):
                raise ValueError(f"空间父子链断裂: {[r[0] for r in rest]}")
            pending = rest
        for (eid, etype, attributes, state, sid, ox, oy, oz, yaw, visibility) in self._conn.execute(
            "SELECT id,entity_type,attributes,state,space_id,ox,oy,oz,yaw,visibility FROM entities"
        ).fetchall():
            world.entities.add(Entity(
                id=eid, entity_type=EntityType(etype),
                attributes=json.loads(attributes), state=json.loads(state),
                space_id=sid,
                local_transform=LocalTransform(origin=Vec3(x=ox, y=oy, z=oz), yaw=yaw),
                visibility=bool(visibility),
            ))
        for (mid, owner, subject, sid, event_id, summary, cause_ids, cause_depth,
             prominence, importance, tick, kind, tombstone, extra) in self._conn.execute(
            "SELECT id,owner_id,subject_id,space_id,event_id,summary,cause_ids,cause_depth,"
            "prominence,importance,tick,relation_kind,is_tombstone,extra FROM memory"
        ).fetchall():
            world.memory.add(MemoryNode(
                id=mid, owner_id=owner, subject_id=subject, space_id=sid, event_id=event_id,
                summary=summary, cause_ids=json.loads(cause_ids), cause_depth=cause_depth,
                prominence=prominence, importance=importance, tick=tick,
                relation_kind=kind, is_tombstone=bool(tombstone), extra=json.loads(extra),
            ))
        for (a, b, kind, ab, ba, created, updated) in self._conn.execute(
            "SELECT a,b,kind,ab,ba,created_tick,updated_tick FROM edges"
        ).fetchall():
            edge = world.graph.ensure(a, b, created)
            edge.relations[kind] = DirectionalWeights(ab=ab, ba=ba)
            edge.updated_tick = updated
        for event in self._load_events():
            world.events.append(event)
            world.tick = max(world.tick, event.tick)
        # 序号必须从已载入的事件恢复，否则重开存档会重新从 1 编号，
        # 撞上 SQLite 里已有的 event_id 被 INSERT OR IGNORE 静默丢弃，
        # JSONL 真源永远不增长，记忆引用的事件也就查不到。
        best = 0
        for event in world.events.all():
            tail = event.event_id.rsplit("-", 1)[-1]
            if tail.isdigit():
                best = max(best, int(tail))
        world._seq = max(world._seq, best)  # noqa: SLF001 - 序号是 World 的内部状态
        return world

    def _load_events(self) -> list[Event]:
        # JSONL 是真源，但它可能被手工截断或误删过一次：以 SQLite 里的事件为底，
        # 再把 JSONL 里多出来的事件补进来（并集），按 tick + 序号排序。
        # 否则重开存档会载不到历史 → 序号从 1 重来 → 新事件撞 id 被静默丢弃，
        # 记忆里引用的旧事件查不到，页面直接 KeyError: 未知事件。
        out: list[Event] = []
        rows = self._conn.execute(
            "SELECT event_id,tick,ts,action_type,actor_id,target_id,cause_ids,effects,relations,payload "
            "FROM events ORDER BY seq"
        ).fetchall()
        for (eid, tick, ts, action, actor, target, cause_ids, effects, relations, payload) in rows:
            out.append(Event.model_validate({
                "event_id": eid, "tick": tick, "ts": ts, "action_type": action,
                "actor_id": actor, "target_id": target,
                "cause_ids": json.loads(cause_ids),
                "effects": json.loads(effects),
                "relations": json.loads(relations),
                "payload": json.loads(payload),
            }))
        if self.events is not None and self.events.path.exists():
            try:
                journal = self.events.read_all()
            except Exception:  # noqa: BLE001 - 坏行不该拖垮整个存档
                journal = []
            seen = {e.event_id for e in out}
            extra = [e for e in journal if e.event_id not in seen]
            if extra:
                out.extend(extra)

        def _order(ev: Event) -> tuple[int, int]:
            tail = ev.event_id.rsplit("-", 1)[-1]
            return (ev.tick, int(tail) if tail.isdigit() else 0)

        out.sort(key=_order)
        return out
