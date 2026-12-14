from countershift.core.types import PlayerStyle
from countershift.modeling.style_classifier import (
    HumanRobustClassifier,
    RuleClassifier,
    SmoothedStyleEstimator,
    StyleEstimate,
)
from countershift.telemetry.features import FEATURE_NAMES, FeatureVector


class Fake:
    def __init__(self, values):
        self.values = iter(values)

    def predict(self, _):
        s, c = next(self.values)
        return StyleEstimate(s, c, {s: c}, {})


def fv(t):
    return FeatureVector({n: 0.0 for n in FEATURE_NAMES}, t, t + 1, 20)


def test_single_outlier_does_not_switch_style():
    e = SmoothedStyleEstimator(
        Fake(
            [(PlayerStyle.AGGRESSIVE, 0.9)] * 2
            + [(PlayerStyle.DEFENSIVE, 0.9)]
            + [(PlayerStyle.AGGRESSIVE, 0.9)] * 2
        )
    )
    [e.update(fv(i)) for i in range(5)]
    assert e.stable_style == PlayerStyle.AGGRESSIVE


def test_sustained_change_switches_within_n_windows():
    e = SmoothedStyleEstimator(Fake([(PlayerStyle.DEFENSIVE, 0.9)] * 5))
    [e.update(fv(i)) for i in range(5)]
    assert e.stable_style == PlayerStyle.DEFENSIVE


def test_defensive_style_requires_longer_confirmation_when_configured():
    e = SmoothedStyleEstimator(
        Fake([(PlayerStyle.DEFENSIVE, 0.9)] * 3), defensive_k=5
    )
    [e.update(fv(i)) for i in range(3)]
    assert e.stable_style == PlayerStyle.UNKNOWN


def test_low_confidence_is_rejected():
    e = SmoothedStyleEstimator(Fake([(PlayerStyle.DEFENSIVE, 0.1)] * 5))
    [e.update(fv(i)) for i in range(5)]
    assert e.stable_style == PlayerStyle.UNKNOWN


def test_hold_time_is_tracked():
    e = SmoothedStyleEstimator(Fake([(PlayerStyle.AGGRESSIVE, 0.9)] * 5))
    [e.update(fv(i)) for i in range(5)]
    assert e.hold_time >= 1


def test_unknown_is_permitted_during_warmup():
    e = SmoothedStyleEstimator(Fake([(PlayerStyle.UNKNOWN, 0.1)] * 5))
    [e.update(fv(i)) for i in range(5)]
    assert e.stable_style == PlayerStyle.UNKNOWN


def make_features(**updates):
    values = {n: 0.0 for n in FEATURE_NAMES}
    values.update(updates)
    return FeatureVector(values, 0.0, 1.0, 20)


def test_rule_classifier_category_boundaries():
    classifier = RuleClassifier()
    assert (
        classifier.predict(make_features(attack_rate=1.5, avg_distance=149.9)).style
        == PlayerStyle.AGGRESSIVE
    )
    assert (
        classifier.predict(make_features(hit_and_run_index=0.35)).style == PlayerStyle.HIT_AND_RUN
    )
    assert (
        classifier.predict(make_features(avg_distance=250, attack_rate=0.79)).style
        == PlayerStyle.DEFENSIVE
    )
    assert (
        classifier.predict(make_features(avg_distance=200, attack_rate=1.0)).style
        == PlayerStyle.UNKNOWN
    )


def test_rule_classifier_uses_new_retreat_feature_confidence():
    estimate = RuleClassifier().predict(
        make_features(retreat_after_attack=0.70, hit_and_run_index=0.0)
    )
    assert estimate.style == PlayerStyle.HIT_AND_RUN
    assert estimate.confidence >= 0.55


def test_human_robust_classifier_recovers_close_range_rush():
    learned = Fake([(PlayerStyle.HIT_AND_RUN, 0.8)])
    classifier = HumanRobustClassifier(learned)
    estimate = classifier.predict(
        make_features(
            attack_rate=1.8,
            approach_frac=0.4,
            engage_frac=0.6,
            avg_distance=140,
        )
    )
    assert estimate.style == PlayerStyle.AGGRESSIVE
    assert estimate.evidence["human_aggressive_override"] == 1.0


def test_human_robust_classifier_does_not_call_running_hit_and_run():
    learned = Fake([(PlayerStyle.HIT_AND_RUN, 0.8)])
    classifier = HumanRobustClassifier(learned)
    estimate = classifier.predict(make_features(attack_rate=0.0, avg_distance=320))
    assert estimate.style == PlayerStyle.DEFENSIVE
    assert estimate.evidence["human_no_attack_override"] == 1.0


def test_unknown_can_clear_a_previous_stable_style():
    e = SmoothedStyleEstimator(
        Fake([(PlayerStyle.AGGRESSIVE, 0.9)] * 3 + [(PlayerStyle.UNKNOWN, 0.1)] * 3)
    )
    for index in range(6):
        estimate = e.update(fv(index))
    assert estimate.style == PlayerStyle.UNKNOWN
    assert estimate.confidence == 0.0
