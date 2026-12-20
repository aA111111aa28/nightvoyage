"""记忆工作台（编辑 / 固定 / 归档）、记忆流水更新与 D20 优势规则。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import world_core as wc  # noqa: E402
from spatial_memory import MemoryNode, MemoryTree, World  # noqa: E402
from spatial_memory.persistence import MemoryJournal, SqliteStore  # noqa: E402


def _engine(tmp_path: Path, world_id: str = "ashen") -> wc.WorldEngine:
    return wc.WorldEngine(world_id, data_dir=tmp_path)


class FixedRng:
    def __init__(self, *rolls: int) -> None:
        self.rolls = list(rolls)

    def randint(self, a: int, b: int) -> int:
        assert (a, b) == (1, 20)
        return self.rolls.pop(0)


def test_journal_appends_updates_and_replay_restores_flags(tmp_path: Path) -> None:
    path = tmp_path / "memories.jsonl"
    journal = MemoryJournal(path)
    node = MemoryNode(id="m1", owner_id="you", space_id="sp", summary="old")
    assert journal.append([node]) == 1
    assert journal.append([node]) == 0
    edited = node.model_copy(update={"summary": "new", "extra": {"pinned": True}})
    assert journal.append([edited]) == 1
    dead = edited.model_copy(update={"is_tombstone": True})
    assert journal.append([dead]) == 1
    assert journal.count() == 1
    got = journal.read_all()[0]
    assert got.summary == "new" and got.pinned and got.is_tombstone

    events = tmp_path / "events.jsonl"
    events.write_text("", encoding="utf-8")
    world = World()
    out = SqliteStore.replay_jsonl(world, events, path)
    assert out["memories"] == 1 and out["skipped"] == 0
    restored = world.memory.get("m1")
    assert restored.summary == "new" and restored.pinned and restored.is_tombstone


def test_memory_workbench_pin_archive_edit_and_persist(tmp_path: Path) -> None:
    eng = _engine(tmp_path)
    out = eng.turn("我问老板有没有见过灰袍人", "tavern", None)
    assert out
    rows = eng.memory_workbench()
    assert rows
    mid = rows[0]["id"]
    space = eng.space_of("tavern")

    eng.edit_memory(mid, summary="改写后的记忆", importance=0.9)
    eng.pin_memory(mid, True)
    eng.archive_memory(mid, True)
    row = next(r for r in eng.memory_workbench() if r["id"] == mid)
    assert row["summary"] == "改写后的记忆"
    assert row["importance"] == 0.9 and row["pinned"] and row["archived"]

    # 归档：默认检索看不到；审计通道仍能看到
    default_ids = {r["memory"].id for r in eng.world.retrieve(wc.ME, space_id=space, limit=None)}
    audit_ids = {r["memory"].id for r in eng.world.retrieve(
        wc.ME, space_id=space, audit_mode=True, limit=None)}
    assert mid not in default_ids
    assert mid in audit_ids
    audit = {r["id"]: r for r in eng.world.audit()}
    assert audit[mid]["archived"] and audit[mid]["pinned"]

    # 取消归档后，固定项绕过极高的分数门槛
    eng.archive_memory(mid, False)
    pinned_ids = {r["memory"].id for r in eng.world.retrieve(
        wc.ME, space_id=space, min_score=9.9, limit=None)}
    assert mid in pinned_ids

    eng.close()
    eng2 = _engine(tmp_path)
    row2 = next(r for r in eng2.memory_workbench() if r["id"] == mid)
    assert row2["summary"] == "改写后的记忆" and row2["importance"] == 0.9
    assert row2["pinned"] and not row2["archived"]
    eng2.close()


def test_memory_edit_validation_and_tombstone_guard(tmp_path: Path) -> None:
    eng = _engine(tmp_path)
    eng.turn("我调查墙上的痕迹", "tavern", None)
    mid = eng.memory_workbench()[0]["id"]
    try:
        eng.edit_memory(mid, summary="")
        raise AssertionError("empty summary should fail")
    except ValueError:
        pass
    try:
        eng.edit_memory(mid, summary="x" * 401)
        raise AssertionError("overlong summary should fail")
    except ValueError:
        pass
    eng.world.memory.tombstone(mid)
    try:
        eng.pin_memory(mid, True)
        raise AssertionError("tombstone should not be pinned")
    except ValueError:
        pass


def test_pinned_memory_does_not_decay_and_materialize_skips(tmp_path: Path) -> None:
    tree = MemoryTree()
    node = tree.add(MemoryNode(id="m1", owner_id="you", space_id="sp", summary="x",
                               tick=0, importance=0.2))
    assert node.effective_score(1000) < node.effective_score(0)
    tree.set_flagged("m1", pinned=True)
    pinned = tree.get("m1")
    assert pinned.effective_score(1000) == pinned.effective_score(0)
    touched = tree.materialize("m1", 1000)
    assert touched.prominence == pinned.prominence and touched.tick == 0


def test_advantage_disadvantage_and_custom_check(tmp_path: Path) -> None:
    assert wc.check_mode("我拔剑砍向守卫，有优势") == "advantage"
    assert wc.check_mode("我拔剑砍向守卫，处于下风") == "disadvantage"
    assert wc.check_mode("有优势也有劣势") == "normal"

    eng = _engine(tmp_path)
    before = eng.sheet()
    adv = eng.roll_check("我拔剑砍向守卫，有优势", rng=FixedRng(4, 17))
    assert adv and adv["mode"] == "advantage" and adv["rolls"] == [4, 17]
    assert adv["roll"] == 17 and adv["ok"] and eng.sheet()["体质"] == before["体质"]
    brief = wc.check_brief(adv)
    assert "优势" in brief and "4/17" in brief

    dis = eng.roll_check("我强行拔剑砍向守卫，处于下风", rng=FixedRng(17, 4))
    assert dis and dis["mode"] == "disadvantage" and dis["rolls"] == [17, 4]
    assert dis["roll"] == 4 and not dis["ok"]
    assert eng.sheet()["体质"] == before["体质"] - 1

    custom = eng.roll_check("一句无关的话", rng=FixedRng(5), stat="理智", dc=99)
    assert custom and custom["stat"] == "理智" and custom["dc"] == 30 and custom["roll"] == 5
    assert eng.sheet()["理智"] == before["理智"] - 1
