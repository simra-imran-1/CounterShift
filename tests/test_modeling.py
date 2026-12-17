import numpy as np
from countershift.modeling.dataset import CorpusBuilder
from countershift.modeling.evaluate_model import evaluate
from countershift.modeling.style_classifier import HumanRobustClassifier, StyleEstimate
from countershift.policy.base import IntervalReport, PolicyConfig
from countershift.policy.qlearning import QLearningPolicy
from countershift.core.types import BossMode, PlayerStyle
from countershift.telemetry.features import FEATURE_NAMES, FeatureVector


class _UnknownLearned:
    def predict(self, _features):
        return StyleEstimate(PlayerStyle.UNKNOWN, 0.0, {}, {})


def row(i, style):
    return {
        "fight_id": f"f{i}",
        "style_label": style,
        "label_ambiguous": style == "unknown",
        "bot_kind": "random",
        "avg_distance": 100,
        "attack_rate": 2,
        "dodge_rate": 0,
        "idle_ratio": 0,
        "closing_speed": -1,
        "range_volatility": 1,
        "attack_after_telegraph_rate": 0,
        "dodge_on_telegraph_ratio": 0,
        "damage_taken_rate": 1,
        "hit_and_run_index": 0,
    }


def test_split_is_fight_disjoint():
    df = __import__("pandas").DataFrame(
        [row(i, s) for i, s in enumerate(("aggressive", "defensive", "hit_and_run", "unknown") * 2)]
    )
    a, b = CorpusBuilder.split_by_fight(df, 0.5, 0)
    assert set(a.fight_id).isdisjoint(set(b.fight_id))


def test_training_view_excludes_ambiguous():
    df = __import__("pandas").DataFrame([row(0, "unknown"), row(1, "aggressive")])
    features, _y, _g = CorpusBuilder.training_view(df)
    assert len(features) == 1 and list(features.columns) == list(FEATURE_NAMES)


def test_evaluate_known_values():
    result = evaluate(
        np.array(["aggressive", "defensive", "hit_and_run"]),
        np.array(["aggressive", "defensive", "hit_and_run"]),
    )
    assert result["accuracy"] == 1.0 and result["macro_f1"] == 1.0


def test_manual_passive_retreat_is_defensive_only_when_window_ready():
    values = {name: 0.0 for name in FEATURE_NAMES}
    values.update(avg_distance=158.0, attack_rate=0.0, retreat_frac=0.6)
    classifier = HumanRobustClassifier(
        _UnknownLearned(), {"human_hit_and_run_min_attack_rate": 0.25}
    )
    classifier.manual_mode = True
    not_ready = FeatureVector(values, 0.0, 1.0, 19)
    ready = FeatureVector(values, 0.0, 1.0, 20)
    assert classifier.predict(not_ready).style == PlayerStyle.UNKNOWN
    assert classifier.predict(ready).style == PlayerStyle.DEFENSIVE
    values["retreat_frac"] = 0.0
    values["avg_distance"] = 100.0
    assert classifier.predict(FeatureVector(values, 0.0, 1.0, 20)).style == PlayerStyle.UNKNOWN


def test_q_learning_updates_the_mode_that_remains_active():
    policy = QLearningPolicy(PolicyConfig(), gamma=0.5)
    policy.reset(1)
    report = IntervalReport(
        damage_dealt=4.0,
        damage_taken=1.0,
        player_style_guess=PlayerStyle.AGGRESSIVE,
        chosen_mode=BossMode.CHASE,
        boss_phase=1,
        next_style=PlayerStyle.AGGRESSIVE,
        next_phase=1,
    )
    before = policy.table.q(PlayerStyle.AGGRESSIVE, 1, BossMode.CHASE)
    policy.observe(report)
    assert policy.table.q(PlayerStyle.AGGRESSIVE, 1, BossMode.CHASE) != before


def test_greedy_q_learning_stays_greedy_after_reset():
    policy = QLearningPolicy(PolicyConfig(), eps0=0.5, eps_min=0.05, eps_decay=0.97)
    policy.greedy = True
    policy.reset(7)
    assert policy.epsilon == 0.0
