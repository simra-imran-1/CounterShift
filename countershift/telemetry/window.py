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

STATUS: implemented sliding time window.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from statistics import mean, pstdev

from countershift.telemetry.features import FeatureVector


@dataclass(slots=True)
class Sample:
    t: float
    distance: float
    player_speed: float
    attack_count: int  # attacks since the previous sample
    dodge_count: int
    damage_taken: float
    boss_telegraph: bool
    player_radial_speed: float = 0.0
    boss_vulnerable: bool = False
    boss_melee_range: float = 74.0
    arena_width: float = 912.0
    arena_height: float = 552.0
    near_wall: bool = False
    attack_hits: int = 0  # attacks that reached the boss (a shield block counts)


class SlidingWindow:
    """Bounded ring buffer of ``Sample`` at a fixed rate.

    Implementation details:
        * ``push(sample)`` — overwrite oldest when full
        * ``__len__``, ``clear()``
        * ``duration`` — actual covered time (shrinks during warm-up)
        * ``rows()`` — iterate newest-last for the extractor
        * ``reset_anchor(t)`` — after a mode switch, for per-mode statistics
    """

    def __init__(self, capacity: int = 120, sample_hz: float = 20.0) -> None:
        self.capacity = capacity
        self.sample_hz = sample_hz
        self._rows = deque(maxlen=capacity)

    def push(self, sample: Sample) -> None:
        self._rows.append(sample)

    def clear(self) -> None:
        self._rows.clear()

    def __len__(self) -> int:
        return len(self._rows)

    @property
    def duration(self) -> float:
        if not self._rows:
            return 0.0
        if len(self._rows) == 1:
            return 1.0 / self.sample_hz
        return self._rows[-1].t - self._rows[0].t + 1.0 / self.sample_hz

    def rows(self) -> list[Sample]:
        return list(self._rows)

    def since(self, seconds: float) -> list[Sample]:
        if not self._rows:
            return []
        cutoff = self._rows[-1].t - seconds
        return [row for row in self._rows if row.t >= cutoff]

    def reset_anchor(self, t: float) -> None:
        self._rows = deque((row for row in self._rows if row.t >= t), maxlen=self.capacity)


class FeatureExtractor:
    """Turns a ``SlidingWindow`` into a ``FeatureVector``.

    Each feature is a small, independently testable function:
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

    def __init__(self, window: SlidingWindow, params=None) -> None:
        self.window = window
        from countershift.telemetry.features import FeatureParams

        self.params = params or FeatureParams(sample_hz=window.sample_hz)

    def extract(self, now: float) -> FeatureVector:
        rows = self.window.rows()
        values = {
            name: getattr(self, f"_{name}")(rows)
            for name in (
                "avg_distance",
                "attack_rate",
                "dodge_rate",
                "idle_ratio",
                "closing_speed",
                "range_volatility",
                "attack_after_telegraph_rate",
                "dodge_on_telegraph_ratio",
                "damage_taken_rate",
                "hit_and_run_index",
                "approach_frac",
                "retreat_frac",
                "engage_frac",
                "attacks_per_approach",
                "punish_attack_ratio",
                "retreat_after_attack",
                "corner_frac",
            )
        }
        # Live-play evidence only: not in FEATURE_NAMES, so the trained model never sees it.
        attacks = sum(row.attack_count for row in rows)
        hits = sum(row.attack_hits for row in rows)
        values["attack_hit_ratio"] = min(1.0, hits / attacks) if attacks else 0.0
        end = now if now is not None else (rows[-1].t if rows else 0.0)
        start = rows[0].t if rows else end
        return FeatureVector(values, start, end, len(rows))

    # --- individual features (pure functions over rows) ---------------------
    def _avg_distance(self, rows: list[Sample]) -> float:
        return mean(row.distance for row in rows) if rows else 0.0

    def _attack_rate(self, rows: list[Sample]) -> float:
        return (
            sum(row.attack_count for row in rows) / self.window.duration
            if self.window.duration
            else 0.0
        )

    def _dodge_rate(self, rows: list[Sample]) -> float:
        return (
            sum(row.dodge_count for row in rows) / self.window.duration
            if self.window.duration
            else 0.0
        )

    def _idle_ratio(self, rows: list[Sample]) -> float:
        return (
            sum(row.player_speed < self.params.idle_speed_eps for row in rows) / len(rows)
            if rows
            else 0.0
        )

    def _closing_speed(self, rows: list[Sample]) -> float:
        if len(rows) < 2 or rows[-1].t == rows[0].t:
            return 0.0
        return (rows[-1].distance - rows[0].distance) / (rows[-1].t - rows[0].t)

    def _range_volatility(self, rows: list[Sample]) -> float:
        return pstdev(row.distance for row in rows) if len(rows) > 1 else 0.0

    def _telegraph_episodes(self, rows):
        episodes = []
        start = None
        end = None
        for row in rows:
            if row.boss_telegraph and start is None:
                start = row.t
            if not row.boss_telegraph and start is not None:
                episodes.append((start, end if end is not None else start))
                start = None
            if row.boss_telegraph:
                end = row.t
        if start is not None:
            episodes.append((start, end if end is not None else start))
        return episodes

    def _episode_ratio(self, rows, field):
        episodes = self._telegraph_episodes(rows)
        if not episodes:
            return 0.0
        return sum(
            any(
                getattr(row, field) > 0
                and start <= row.t <= end + self.params.telegraph_reaction_window
                for row in rows
            )
            for start, end in episodes
        ) / len(episodes)

    def _attack_after_telegraph_rate(self, rows):
        return self._episode_ratio(rows, "attack_count")

    def _dodge_on_telegraph_ratio(self, rows):
        return self._episode_ratio(rows, "dodge_count")

    def _damage_taken_rate(self, rows):
        return (
            sum(row.damage_taken for row in rows) / self.window.duration
            if self.window.duration
            else 0.0
        )

    def _hit_and_run_index(self, rows: list[Sample]) -> float:
        attacks = [row.t for row in rows for _ in range(row.attack_count)]
        considered = retreating = 0
        for attack_t in attacks:
            future = [
                row
                for row in rows
                if attack_t < row.t <= attack_t + self.params.hit_and_run_retreat_window
            ]
            if len(future) < 2 or future[-1].t < attack_t + self.params.hit_and_run_retreat_window:
                continue
            considered += 1
            if mean(row.player_radial_speed for row in future) >= self.params.retreat_min_speed:
                retreating += 1
        return retreating / considered if considered else 0.0

    def _moving(self, rows):
        return [r for r in rows if r.player_speed >= self.params.idle_speed_eps]

    def _approach_frac(self, rows):
        moving = self._moving(rows)
        return sum(r.player_radial_speed < -10 for r in moving) / len(moving) if moving else 0.0

    def _retreat_frac(self, rows):
        moving = self._moving(rows)
        return sum(r.player_radial_speed > 10 for r in moving) / len(moving) if moving else 0.0

    def _engage_frac(self, rows):
        return (
            sum(r.distance <= 1.5 * r.boss_melee_range for r in rows) / len(rows) if rows else 0.0
        )

    def _approach_episodes(self, rows):
        return sum(
            1
            for i, r in enumerate(rows)
            if r.player_radial_speed < -10 and (i == 0 or rows[i - 1].player_radial_speed >= -10)
        )

    def _attacks_per_approach(self, rows):
        episodes = self._approach_episodes(rows)
        return sum(r.attack_count for r in rows) / episodes if episodes else 0.0

    def _punish_attack_ratio(self, rows):
        attacks = sum(r.attack_count for r in rows)
        return sum(r.attack_count for r in rows if r.boss_vulnerable) / attacks if attacks else 0.0

    def _retreat_after_attack(self, rows):
        attacks = [r.t for r in rows for _ in range(r.attack_count)]
        if not attacks:
            return 0.0
        good = 0
        for t in attacks:
            future = [r for r in rows if t < r.t <= t + 0.6]
            if future and sum(r.player_radial_speed > 10 for r in future) / len(future) >= 0.55:
                good += 1
        return good / len(attacks)

    def _corner_frac(self, rows):
        return sum(r.near_wall for r in rows) / len(rows) if rows else 0.0
