"""Core plumbing: config, rng, clock, arena, events.

These are the guarantees everything else leans on, so the assertions are written as
properties rather than as implementation snapshots.
"""

from __future__ import annotations

import pytest

from countershift.core.arena import Arena, Rect
from countershift.core.clock import FixedStepClock
from countershift.core.config import Config, load_config
from countershift.core.events import EventBus, EventKind, ev_mode_switch
from countershift.core.rng import Rng
from countershift.core.types import BossMode


# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
def test_base_config_loads_expected_values(tmp_path):
    cfg = load_config("base")
    # structural values, not balance values: these should not move while tuning
    assert cfg.get("player.dodge.cooldown") == pytest.approx(1.20)
    assert cfg.get("telemetry.sample_hz") == 20
    assert cfg.get("boss.max_hp") > 0
    assert cfg.get("feel.telegraph_min_duration") >= 0.30


def test_missing_path_returns_default_not_error():
    cfg = Config({"a": {"b": 1}})
    assert cfg.get("a.b") == 1
    assert cfg.get("a.nope", default=5) == 5
    assert cfg.get("completely.absent", default="x") == "x"


def test_require_names_the_full_path():
    cfg = Config({"a": {"b": 1}})
    with pytest.raises(KeyError, match="a.missing"):
        cfg.require("a.missing")


def test_section_and_overrides():
    cfg = Config({"boss": {"max_hp": 600, "chase": {"speed": 190}}})
    assert cfg.section("boss").get("max_hp") == 600
    patched = cfg.with_overrides({"boss.chase.speed": 300, "boss.max_hp": 500})
    assert patched.get("boss.chase.speed") == 300
    assert patched.get("boss.max_hp") == 500
    # original untouched
    assert cfg.get("boss.chase.speed") == 190


def test_deep_merge_overlay_wins_and_base_survives(tmp_path):
    base = tmp_path / "base.yaml"
    overlay = tmp_path / "exp.yaml"
    base.write_text("policy:\n  kind: rule_based\n  decision_interval: 1.0\nevaluation:\n  seeds: 20\n")
    overlay.write_text("policy:\n  kind: q_learning\n")
    cfg = Config.load_merged(base, overlay)
    assert cfg.get("policy.kind") == "q_learning"      # overlay wins
    assert cfg.get("policy.decision_interval") == 1.0  # base survives
    assert cfg.get("evaluation.seeds") == 20


def test_cfg_hash_is_stable_and_value_sensitive():
    a = Config({"x": 1})
    b = Config({"x": 1})
    c = Config({"x": 2})
    assert a.cfg_hash() == b.cfg_hash()
    assert a.cfg_hash() != c.cfg_hash()
    assert len(a.cfg_hash()) == 32


# --------------------------------------------------------------------------- #
# Rng
# --------------------------------------------------------------------------- #
def test_same_seed_same_sequence():
    a, b = Rng(7, "bots"), Rng(7, "bots")
    assert [a.uniform(0, 1) for _ in range(20)] == [b.uniform(0, 1) for _ in range(20)]


def test_different_seed_differs():
    a, b = Rng(1), Rng(2)
    assert [a.random() for _ in range(5)] != [b.random() for _ in range(5)]


def test_fork_is_independent_of_parent_call_order():
    """Adding a new consumer must not reshuffle existing experiment streams."""
    base = Rng(11, "root")
    base.random()                       # sibling noise
    a = base.fork("policy")
    first = [a.random() for _ in range(10)]

    fresh = Rng(11, "root").fork("policy")
    assert first == [fresh.random() for _ in range(10)]


def test_forks_differ_from_each_other():
    parent = Rng(3, "root")
    assert [parent.fork("bots").random() for _ in range(3)] != \
           [parent.fork("policy").random() for _ in range(3)]


def test_chance_extremes():
    rng = Rng(5)
    assert all(rng.chance(1.0) for _ in range(50))
    assert not any(rng.chance(0.0) for _ in range(50))


# --------------------------------------------------------------------------- #
# Clock
# --------------------------------------------------------------------------- #
def test_fixed_step_clock_advances_exactly():
    clock = FixedStepClock(fixed_dt=1 / 60)
    for i in range(1, 61):
        assert clock.tick() == pytest.approx(1 / 60)
        assert clock.frame == i
    assert clock.now == pytest.approx(1.0)


def test_fixed_step_clock_reset():
    clock = FixedStepClock()
    clock.tick()
    clock.reset()
    assert clock.now == 0.0 and clock.frame == 0


# --------------------------------------------------------------------------- #
# Arena
# --------------------------------------------------------------------------- #
def test_resolve_move_clamps_inside_bounds():
    arena = Arena(100, 100)
    pos = arena.resolve_move((95.0, 50.0), (500.0, 0.0), 0.1, radius=5.0)
    assert pos == (95.0, 50.0)      # 100 - radius


def test_resolve_move_keeps_radius_off_the_wall():
    arena = Arena(100, 100)
    assert arena.resolve_move((0.0, 0.0), (-10.0, -10.0), 0.1, radius=14.0) == (14.0, 14.0)


def test_resolve_move_slides_along_wall():
    """Blocked on one axis, the other axis still moves — no sticking."""
    arena = Arena(100, 100)
    x, y = arena.resolve_move((50.0, 99.0), (10.0, 10.0), 0.1, radius=1.0)
    assert x == pytest.approx(51.0)     # x moved
    assert y == pytest.approx(99.0)     # y wall-clamped


def test_distance_and_direction_helpers():
    assert Arena.distance((0, 0), (3, 4)) == pytest.approx(5.0)
    assert Arena.direction((0, 0), (0, 2)) == (0.0, 1.0)
    assert Arena.direction((1, 1), (1, 1)) == (1.0, 0.0)   # degenerate fallback


def test_line_of_sight_open_and_blocked():
    open_arena = Arena(200, 200)
    assert open_arena.has_line_of_sight((10, 10), (190, 190)) is True

    blocked = Arena(200, 200, obstacles=[Rect(90, 90, 20, 20)])
    assert blocked.has_line_of_sight((10, 100), (190, 100)) is False
    assert blocked.has_line_of_sight((10, 10), (60, 60)) is True


def test_rect_clamp_and_contains():
    rect = Rect(0, 0, 100, 50)
    assert rect.center == (50.0, 25.0)
    assert rect.contains((50, 25))
    assert not rect.contains((150, 25))
    assert rect.clamp((150, 60), radius=10) == (90.0, 40.0)


def test_arena_rejects_degenerate_size():
    with pytest.raises(ValueError):
        Arena(0, 100)


# --------------------------------------------------------------------------- #
# Events
# --------------------------------------------------------------------------- #
def test_bus_delivers_to_kind_and_wildcard_handlers():
    bus = EventBus()
    seen_kind, seen_all = [], []
    bus.subscribe(EventKind.MODE_SWITCH, seen_kind.append)
    bus.subscribe(None, seen_all.append)

    ev = ev_mode_switch(1.0, BossMode.CHASE, BossMode.SHIELD, reason="test")
    bus.emit(ev)

    assert seen_kind == [ev]
    assert seen_all == [ev]
    assert ev.data["to"] == "shield"


def test_bus_drain_clears_and_peek_does_not():
    bus = EventBus()
    ev = ev_mode_switch(0.5, BossMode.CHASE, BossMode.RANGED)
    bus.emit(ev)
    assert bus.peek(1) == [ev]
    assert bus.drain() == [ev]
    assert len(bus) == 0


def test_bus_log_is_bounded():
    bus = EventBus(max_log=3)
    for i in range(10):
        bus.emit(ev_mode_switch(float(i), BossMode.CHASE, BossMode.RANGED))
    assert len(bus) == 3
    assert bus.dropped == 7
