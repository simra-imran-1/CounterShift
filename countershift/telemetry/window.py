"""Sliding-window ring buffer: the raw material for every feature.

WHY THIS EXISTS
    The proposal's core trick is turning continuous play into a small statistics
    problem. That transformation needs a cheap, bounded, uniformly-sampled history.
    Doing it here (rather than ad-hoc in-game) means the exact same buffer feeds the
    live HUD and the headless evaluation -> no "it behaves differently in the demo"
    class of bug.

DESIGN
    * Fixed-size ring buffer of samples at ``sample_hz`` (20 Hz default, 6 s window
      -> 120 samples). Bounded memory, O(1) push, O(n) feature extraction at 20 Hz max.
    * Sample = (t, distance, player_speed, player_attacking, player_dodging, boss_telegraph)
      plus counters for events that happened since the previous sample.
    * Event counters (attacks, dodges, damage) are *incremented by the event bus* and
      snapshotted per sample, so rates are exact rather than sampled approximations.

IMPLEMENTATION NOTES
    * Store columns in parallel arrays (array('d')) to avoid per-sample object churn.
    * ``since(duration)`` must return a view, not a copy, on the hot path.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass

from countershift.telemetry.features import FeatureVector


@dataclass(slots=True)
class Sample:
    t: float
    distance: float
    player_speed: float
    attack_count: int        # attacks since the previous sample
    dodge_count: int
    damage_taken: float
    boss_telegraph: bool


class SlidingWindow:
    """Bounded ring buffer of ``Sample`` at a fixed rate.

    TODO(build):
        * ``push(sample)`` — overwrite oldest when full
        * ``__len__``, ``clear()``
        * ``duration`` — actual covered time (shrinks during warm-up)
        * ``rows()`` — iterate newest-last for the extractor
        * ``reset_anchor(t)`` — after a mode switch, for per-mode statistics
    """

    def __init__(self, capacity: int = 120) -> None:
        self.capacity = capacity

    def push(self, sample: Sample) -> None:
        raise NotImplementedError

    def clear(self) -> None:
        raise NotImplementedError

    def __len__(self) -> int:
        raise NotImplementedError


class FeatureExtractor:
    """Turns a ``SlidingWindow`` into a ``FeatureVector``.

    TODO(build) — each feature is a small, independently testable function:
        avg_distance           = mean(s.distance)
        attack_rate            = sum(s.attack_count) / window_duration
        dodge_rate             = sum(s.dodge_count) / window_duration
        idle_ratio             = mean(s.player_speed < idle_speed_eps)
        closing_speed          = mean( (d[i] - d[i-1]) / (t[i] - t[i-1]) )
        range_volatility       = stdev(s.distance)
        attack_after_telegraph_rate  = attacks flagged near telegraphs / telegraph count
        dodge_on_telegraph_ratio     = dodges flagged near telegraphs / telegraph count
        damage_taken_rate      = sum(s.damage_taken) / window_duration
        hit_and_run_index      = attacks followed by retreat within window / attacks

    Guard every division. Return NaN-free vectors — sklearn estimators reject NaN.
    """

    def __init__(self, window: SlidingWindow, params=None) -> None:  # noqa: ANN001
        self.window = window

    def extract(self, now: float) -> FeatureVector:
        raise NotImplementedError("FeatureExtractor.extract")

    # --- individual features (pure functions over rows) ---------------------
    def _avg_distance(self, rows: list[Sample]) -> float:
        raise NotImplementedError

    def _attack_rate(self, rows: list[Sample]) -> float:
        raise NotImplementedError

    def _dodge_rate(self, rows: list[Sample]) -> float:
        raise NotImplementedError

    def _idle_ratio(self, rows: list[Sample]) -> float:
        raise NotImplementedError

    def _closing_speed(self, rows: list[Sample]) -> float:
        raise NotImplementedError

    def _range_volatility(self, rows: list[Sample]) -> float:
        raise NotImplementedError

    def _hit_and_run_index(self, rows: list[Sample]) -> float:
        raise NotImplementedError
