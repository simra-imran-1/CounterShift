from __future__ import annotations

from countershift.core.types import (
    Action,
    BossMode,
    BossSnapshot,
    FightPhase,
    PlayerSnapshot,
    PlayerStyle,
    WorldSnapshot,
)
from countershift.policy.bandit_policy import BanditTable
from countershift.policy.base import IntervalReport, PolicyConfig
from countershift.policy.guard import PolicyFactory
from countershift.policy.qlearning import QTable
from countershift.policy.rule_policy import COUNTER_TABLE, RulePolicy
from countershift.telemetry.features import FeatureVector


def _world(mode: BossMode = BossMode.CHASE, hp: float = 750.0) -> WorldSnapshot:
    player = PlayerSnapshot(
        pos=(100.0, 100.0),
        vel=(0.0, 0.0),
        hp=100.0,
        max_hp=100.0,
        facing=(1.0, 0.0),
        is_dodging=False,
        dodge_cd_remaining=0.0,
        attack_cd_remaining=0.0,
        last_action=Action.IDLE,
    )
    boss = BossSnapshot(
        pos=(200.0, 100.0),
        vel=(0.0, 0.0),
        hp=hp,
        max_hp=750.0,
        mode=mode,
        mode_elapsed=2.0,
        telegraph_active=False,
        telegraph_remaining=0.0,
        telegraph_fraction=0.0,
        is_vulnerable=False,
    )
    return WorldSnapshot(0.0, 912.0, 552.0, player, boss, phase=FightPhase.ADAPTING)


def test_reward_formula_and_clipping() -> None:
    report = IntervalReport(
        damage_dealt=30.0,
        damage_taken=4.0,
        chosen_mode=BossMode.SHIELD,
        switches=2,
        fight_won=True,
    )
    assert report.reward() == 20.0
    assert IntervalReport(damage_taken=100.0).reward() == -20.0


def test_rule_table_covers_all_styles_and_maps_unknown_to_chase() -> None:
    assert set(COUNTER_TABLE) == set(PlayerStyle)
    policy = RulePolicy(PolicyConfig())
    feature = FeatureVector({}, 0.0, 0.0, 0)
    decision = policy.decide(
        _world(BossMode.RANGED),
        feature,
        PlayerStyle.UNKNOWN,
        1.0,
        available=[BossMode.CHASE, BossMode.SHIELD],
    )
    assert decision is not None
    assert decision.mode == BossMode.CHASE


def test_rule_policy_keeps_current_mode() -> None:
    policy = RulePolicy(PolicyConfig())
    feature = FeatureVector({}, 0.0, 0.0, 0)
    assert (
        policy.decide(
            _world(BossMode.CHASE),
            feature,
            PlayerStyle.UNKNOWN,
            1.0,
            available=[BossMode.RANGED, BossMode.SHIELD],
        )
        is None
    )


def test_bandit_incremental_mean_and_q_terminal_update() -> None:
    table = BanditTable()
    table.update(PlayerStyle.AGGRESSIVE, BossMode.SHIELD, 2.0)
    table.update(PlayerStyle.AGGRESSIVE, BossMode.SHIELD, 4.0)
    assert table.q(PlayerStyle.AGGRESSIVE, BossMode.SHIELD) == 3.0

    q = QTable()
    q.update(
        PlayerStyle.AGGRESSIVE,
        1,
        BossMode.SHIELD,
        4.0,
        PlayerStyle.DEFENSIVE,
        2,
        alpha=0.25,
        gamma=0.9,
        terminal=True,
        clip=20.0,
    )
    assert q.q(PlayerStyle.AGGRESSIVE, 1, BossMode.SHIELD) == 1.0


def test_policy_factory_builds_all_policy_kinds() -> None:
    for kind in (
        "static_chase",
        "static_ranged",
        "static_shield",
        "static_slam",
        "rule_based",
        "bandit_ucb",
        "bandit_eps",
        "q_learning",
    ):
        assert PolicyFactory.build(kind).name
