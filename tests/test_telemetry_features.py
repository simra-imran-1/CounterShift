import math

from countershift.core.events import EventBus
from countershift.telemetry.behavior_tracker import BehaviorTracker
from countershift.telemetry.features import FEATURE_NAMES, FeatureVector
from countershift.telemetry.window import FeatureExtractor, Sample, SlidingWindow


def trace(distances, attacks=(), radial=None, speed=None):
    radial = radial or [0.0] * len(distances)
    return [
        Sample(
            i / 20,
            d,
            (speed if speed is not None else (220 if i else 0)),
            int(i in attacks),
            0,
            0,
            False,
            radial[i],
        )
        for i, d in enumerate(distances)
    ]


def features(rows):
    w = SlidingWindow(len(rows))
    [w.push(row) for row in rows]
    return FeatureExtractor(w).extract(rows[-1].t)


def test_perfect_rusher_features():
    f = features(trace([100 - i for i in range(120)], range(0, 120, 7)))
    assert (
        f.values["avg_distance"] < 100
        and f.values["attack_rate"] > 2
        and f.values["closing_speed"] < 0
    )


def test_camper_features():
    f = features(trace([420] * 120, speed=0))
    assert (
        f.values["avg_distance"] == 420
        and f.values["idle_ratio"] == 1
        and f.values["attack_rate"] == 0
    )


def test_hit_and_run_index_separates_patterns():
    attacks = range(5, 105, 20)
    a = features(trace([180] * 120, attacks, [200 if 2 <= i % 20 <= 10 else 0 for i in range(120)]))
    b = features(trace([180] * 120, attacks))
    assert a.values["hit_and_run_index"] > b.values["hit_and_run_index"]


def test_warmup_returns_none():
    assert BehaviorTracker(EventBus()).features(0) is None


def test_no_nan_in_feature_vector():
    for f in (FeatureVector({n: 0 for n in FEATURE_NAMES}, 0, 0, 0), features(trace([1]))):
        assert all(math.isfinite(x) for x in f.as_ordered())
