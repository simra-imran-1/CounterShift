from __future__ import annotations

from countershift.core.types import (
    Action,
    BossMode,
    BossSnapshot,
    Decision,
    FightPhase,
    PlayerSnapshot,
    PlayerStyle,
    WorldSnapshot,
)
from countershift.policy.guard import GuardConfig, PolicyGuard


def _world(mode=BossMode.CHASE, elapsed=2.0, t=2.0):
    player = PlayerSnapshot((0, 0), (0, 0), 100, 100, (1, 0), False, 0, 0, Action.IDLE)
    boss = BossSnapshot((100, 0), (0, 0), 100, 100, mode, elapsed, False, 0, 0, False)
    return WorldSnapshot(t, 900, 500, player, boss, phase=FightPhase.ADAPTING)


def _decision(mode, exploratory=False):
    return Decision(mode, 1.0, "test", PlayerStyle.AGGRESSIVE, "test", exploratory)


def test_guard_requires_windup_and_counts_only_accepted_switches():
    guard = PolicyGuard(GuardConfig(min_dwell_seconds=0.0))
    accepted, reason = guard.check(_world(), _decision(BossMode.SHIELD), 1.0, [BossMode.SHIELD])
    assert accepted is not None and reason == "accepted"
    assert guard.stats()["accepted"] == 1


def test_guard_blocks_live_telegraph():
    world = _world()
    world.boss.telegraph_active = True
    accepted, reason = PolicyGuard(GuardConfig()).check(
        world, _decision(BossMode.SHIELD), 1.0, [BossMode.SHIELD]
    )
    assert accepted is None and reason == "telegraph"
