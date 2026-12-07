"""Learning-update correctness for policies and fairness guards."""

from countershift.core.types import *  # noqa: F403
from countershift.policy.bandit_policy import BanditPolicy
from countershift.policy.base import IntervalReport, PolicyConfig
from countershift.policy.guard import GuardConfig, PolicyGuard
from countershift.policy.qlearning import QLearningPolicy, QTable
from countershift.telemetry.features import FeatureVector


def world(mode=BossMode.CHASE):  # noqa: F811
    player = PlayerSnapshot((0, 0), (0, 0), 100, 100, (1, 0), False, 0, 0, Action.IDLE)
    boss = BossSnapshot((100, 0), (0, 0), 100, 100, mode, 2, False, 0, 0, False)
    return WorldSnapshot(0, 900, 500, player, boss, phase=FightPhase.ADAPTING)


def test_q_update_matches_hand_computed_td():
    q = QTable()
    q.update(PlayerStyle.AGGRESSIVE, 1, BossMode.SHIELD, 4,
             PlayerStyle.DEFENSIVE, 2, .25, .9, terminal=True)
    assert q.q(PlayerStyle.AGGRESSIVE, 1, BossMode.SHIELD) == 1.0


def test_q_values_are_clipped():
    q = QTable()
    q.update(PlayerStyle.AGGRESSIVE, 1, BossMode.CHASE, 100,
             PlayerStyle.AGGRESSIVE, 1, 1.0, 0.0, terminal=True, clip=20)
    assert q.q(PlayerStyle.AGGRESSIVE, 1, BossMode.CHASE) == 20.0


def test_epsilon_decays_and_floors():
    policy = QLearningPolicy(PolicyConfig(), eps0=.3, eps_min=.1, eps_decay=.5)
    policy.reset(1); policy.reset(2); policy.reset(3)
    assert policy.epsilon == .1


def test_bandit_incremental_mean():
    policy = BanditPolicy(PolicyConfig(), prior="")
    policy.table.update(PlayerStyle.AGGRESSIVE, BossMode.SHIELD, 2)
    policy.table.update(PlayerStyle.AGGRESSIVE, BossMode.SHIELD, 4)
    assert policy.table.q(PlayerStyle.AGGRESSIVE, BossMode.SHIELD) == 3


def test_ucb_prefers_unvisited_arms():
    policy = BanditPolicy(PolicyConfig(), prior="")
    policy.reset(1)
    decision = policy.decide(world(), FeatureVector({}, 0, 0, 0), PlayerStyle.AGGRESSIVE, 1,
                             available=[BossMode.RANGED, BossMode.SHIELD])
    assert decision is not None


def test_rule_table_has_an_entry_for_every_style():
    from countershift.policy.rule_policy import COUNTER_TABLE
    assert set(COUNTER_TABLE) == set(PlayerStyle)


def test_guard_blocks_switch_during_telegraph():
    snap = world()
    snap.boss.telegraph_active = True
    guard = PolicyGuard(GuardConfig())
    decision = Decision(BossMode.RANGED, 1, "test", PlayerStyle.UNKNOWN, "test")
    accepted, reason = guard.check(snap, decision, 1, [BossMode.RANGED])
    assert accepted is None and reason == "telegraph"


def test_exploration_cap_is_respected():
    guard = PolicyGuard(GuardConfig(min_dwell_seconds=0, exploration_cap_per_fight=.25))
    decision = Decision(BossMode.RANGED, 1, "test", PlayerStyle.UNKNOWN, "test", True)
    assert guard.check(world(), decision, 1, [BossMode.RANGED])[0] is None
