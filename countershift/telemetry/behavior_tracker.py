"""Wires the event bus + world snapshots into a SlidingWindow.

WHY THIS EXISTS
    Something has to sit between "the fight is happening" and "here is a statistically
    clean window". That is this class. It owns:
      * the fixed-rate sampler (so features don't depend on frame rate),
      * the per-sample event counters (attacks, dodges, damage taken),
      * the telegraph correlation flags used by the "punishes openings" features,
      * detection of the fight's first N seconds (warm-up) where features are unreliable.

    Separation of concerns: ``window.py`` knows statistics, this file knows game events.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from countershift.core.events import Event, EventBus, EventKind
from countershift.core.types import WorldSnapshot
from countershift.telemetry.features import FeatureVector
from countershift.telemetry.window import FeatureExtractor, SlidingWindow


class BehaviorTracker:
    """Subscribes to events, samples the world, exposes ready FeatureVectors.

    TODO(build):
        * ``__init__(bus, sample_hz, window_seconds)`` -> subscribe to the event kinds
          below and build ``SlidingWindow`` + ``FeatureExtractor``.
        * ``on_event(ev)`` -> increment the pending counters for this sample period:
            PLAYER_ATTACK   -> attack_count, and stamp t for hit-and-run detection
            PLAYER_DODGE    -> dodge_count, and stamp for telegraph correlation
            PLAYER_DAMAGED  -> damage_taken
            BOSS_ATTACK     -> telegraph timestamp (mode wind-up start)
        * ``tick(snapshot, dt)`` -> when the sample period elapses, push a Sample:
            distance       = |player.pos - boss.pos|
            player_speed   = |player.vel|
            attack/dodge/damage = accumulated since the previous sample, then reset
            boss_telegraph = snapshot.boss.telegraph_active
        * ``features(now) -> FeatureVector | None`` -> None until min_samples_ready.
        * ``reset()`` -> new fight; also called on policy switch so we never blend
          statistics across experiments.
    """

    def __init__(self, bus: EventBus, sample_hz: float = 20.0,
                 window_seconds: float = 6.0) -> None:
        self.bus = bus
        self.window = SlidingWindow(capacity=int(sample_hz * window_seconds))
        self.extractor = FeatureExtractor(self.window)

    def on_event(self, ev: Event) -> None:
        raise NotImplementedError("BehaviorTracker.on_event")

    def tick(self, snapshot: WorldSnapshot, dt: float) -> None:
        raise NotImplementedError("BehaviorTracker.tick")

    def features(self, now: float) -> FeatureVector | None:
        raise NotImplementedError

    def reset(self) -> None:
        raise NotImplementedError

    # --- debugging aid for the HUD -----------------------------------------
    def latest_counts(self) -> dict[str, float]:
        """Handy raw numbers for the debug overlay (attacks/s, dodges/s, distance)."""
        raise NotImplementedError
