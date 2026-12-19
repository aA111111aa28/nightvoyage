import pytest

from spatial_memory.entities import EntityType
from spatial_memory.events import ActionType, Effect, Event, EventLog
from spatial_memory.world import World


def _world() -> World:
    world = World()
    world.add_space("hall", z_interval=[0, 3])
    world.spawn("hero", EntityType.CHARACTER, "hall", state={"hp": 100, "status": "alive"})
    world.spawn("orc", EntityType.CHARACTER, "hall", state={"hp": 50, "status": "alive"})
    return world


def test_append_is_idempotent_by_event_id():
    log = EventLog()
    ev = Event(event_id="e1", tick=0, action_type=ActionType.TALK, actor_id="a")
    log.append(ev)
    log.append(ev)
    assert len(log) == 1


def test_cause_must_exist_and_not_be_in_the_future():
    log = EventLog()
    with pytest.raises(ValueError):
        log.append(Event(event_id="e2", tick=5, action_type=ActionType.MOVE,
                         actor_id="a", cause_ids=["ghost"]))
    log.append(Event(event_id="e1", tick=5, action_type=ActionType.MOVE, actor_id="a"))
    with pytest.raises(ValueError):
        log.append(Event(event_id="e3", tick=4, action_type=ActionType.MOVE,
                         actor_id="a", cause_ids=["e1"]))


def test_effects_carry_before_and_after_snapshots():
    world = _world()
    before = world.entities.get("orc").snapshot()
    event = world.perform(ActionType.ATTACK, "hero", target_id="orc",
                          changes={"orc": {"hp": 40, "status": "wounded"}})
    assert event.effects[0].before == before
    assert event.effects[0].after == {"hp": 40, "status": "wounded"}
    assert world.entities.get("orc").state["hp"] == 40


def test_replay_advances_state_to_tick():
    world = _world()
    world.perform(ActionType.ATTACK, "hero", target_id="orc",
                  changes={"orc": {"hp": 40, "status": "wounded"}}, tick=1)
    world.perform(ActionType.ATTACK, "hero", target_id="orc",
                  changes={"orc": {"hp": 20, "status": "wounded"}}, tick=2)
    world.entities.set_state("orc", {"hp": 1, "status": "alive"})
    assert world.replay(1) >= 1
    assert world.entities.get("orc").state["hp"] == 40


def test_revert_rolls_back_to_before_snapshot():
    world = _world()
    atk = world.perform(ActionType.ATTACK, "hero", target_id="orc",
                        changes={"orc": {"hp": 40, "status": "wounded"}}, tick=1)
    world.perform(ActionType.ATTACK, "hero", target_id="orc",
                  changes={"orc": {"hp": 0, "status": "dead"}}, tick=2)
    assert world.entities.get("orc").state["status"] == "dead"
    world.revert_to(atk.event_id)
    assert world.entities.get("orc").state == {"hp": 50, "status": "alive"}


def test_state_at_is_pure_reconstruction():
    world = _world()
    atk = world.perform(ActionType.ATTACK, "hero", target_id="orc",
                        changes={"orc": {"hp": 40, "status": "wounded"}}, tick=1)
    world.perform(ActionType.ATTACK, "hero", target_id="orc",
                  changes={"orc": {"hp": 0, "status": "dead"}}, tick=2)
    state = world.state_at(atk.event_id)
    assert state["orc"] == {"hp": 50, "status": "alive"}


def test_causal_walk_up_and_down():
    world = _world()
    e1 = world.perform(ActionType.MOVE, "hero", tick=1)
    e2 = world.perform(ActionType.ATTACK, "hero", target_id="orc",
                       changes={"orc": {"hp": 40}}, cause_ids=[e1.event_id], tick=2)
    e3 = world.perform(ActionType.ATTACK, "hero", target_id="orc",
                       changes={"orc": {"hp": 0}}, cause_ids=[e2.event_id], tick=3)
    assert world.events.causal_ancestors([e3.event_id], depth=2) == [e2.event_id, e1.event_id]
    assert world.events.causal_descendants([e1.event_id], depth=1) == [e2.event_id]
