from __future__ import annotations

from types import SimpleNamespace

from countershift.core.clock import FixedStepClock
from countershift.core.types import BossMode, Decision, FightPhase, PlayerStyle
from countershift.evaluation.harness import SweepRunner
from countershift.play.ai_controller import AIController, FakeStyleSource
from countershift.policy.base import PolicyConfig


def test_harness_cell_honours_difficulty_and_records_result():
    row = SweepRunner._run_cell(
        "static_chase",
        "rusher",
        0,
        max_fight_seconds=2.0,
        config_path="base",
        save_logs=False,
        difficulty="easy",
    )
    assert row["difficulty"] == "easy"
    assert row["player_max_hp"] == 520
    assert row["boss_max_hp"] == 1630
    assert row["outcome"] in {"boss_win", "player_win", "draw", "aborted"}


def test_harness_cell_is_seed_deterministic():
    kwargs = dict(
        max_fight_seconds=2.0,
        config_path="base",
        save_logs=False,
        difficulty="medium",
    )
    left = SweepRunner._run_cell("static_chase", "rusher", 3, **kwargs)
    right = SweepRunner._run_cell("static_chase", "rusher", 3, **kwargs)
    for key in ("outcome", "duration", "boss_dmg", "player_dmg", "mode_counts", "style_counts"):
        assert left[key] == right[key]


def test_q_learning_staying_put_is_not_reported_as_switch():
    class StayPolicy:
        name = "q_learning"
        cfg = PolicyConfig()

        def __init__(self):
            self.feedback = []

        def reset(self, _seed):
            pass

        def decide(self, world, features, style, now, available=None):
            return Decision(BossMode.CHASE, 1.0, "q: chase", style, self.name)

        def observe(self, report):
            pass

        def decision_feedback(self, decision, accepted):
            self.feedback.append((decision, accepted))

    clock = FixedStepClock()
    fight = SimpleNamespace(
        clock=clock,
        seed=0,
        boss=SimpleNamespace(mode=BossMode.CHASE, switch_count=0),
        damage_dealt=0.0,
        damage_taken=0.0,
        outcome=None,
        is_over=False,
        player=SimpleNamespace(stats=SimpleNamespace(max_hp=100.0)),
        registry=SimpleNamespace(can_enter=lambda boss, mode: (False, "same")),
        bus=None,
        style_counts={},
        request_mode=lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("switched")),
    )
    policy = StayPolicy()
    controller = AIController(
        fight, policy, FakeStyleSource([PlayerStyle.AGGRESSIVE]), cfg=None
    )
    world = SimpleNamespace(
        t=0.0,
        phase=FightPhase.ADAPTING,
        boss=SimpleNamespace(mode=BossMode.CHASE),
    )
    controller.on_ai_tick(world, 1 / 60)
    assert policy.feedback and policy.feedback[-1][1] is True
    assert controller.last_switch_t is None
    assert controller.counter_decisions == 0
