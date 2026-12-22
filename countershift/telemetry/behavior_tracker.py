"""Wires the event bus + world snapshots into a SlidingWindow.

WHY THIS EXISTS
    Something has to sit between "the fight is happening" and "here is a statistically
    clean window". That is this class. It owns:
      * the fixed-rate sampler (so features don't depend on frame rate),
      * the per-sample event counters (attacks, dodges, damage taken),
      * the telegraph correlation flags used by the "punishes openings" features,
      * detection of the fight's first N seconds (warm-up) where features are unreliable.

    Separation of concerns: ``window.py`` knows statistics, this file knows game events.

STATUS: implemented telemetry tracker.
"""

from __future__ import annotations

from countershift.core.events import Event, EventBus, EventKind
from countershift.core.types import WorldSnapshot
from countershift.telemetry.features import FeatureVector
from countershift.telemetry.window import FeatureExtractor, Sample, SlidingWindow


class BehaviorTracker:
    """Subscribes to events, samples the world, exposes ready FeatureVectors.

    Responsibilities:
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

    def __init__(
        self, bus: EventBus, sample_hz: float = 20.0, window_seconds: float = 6.0, params=None
    ) -> None:
        self.bus = bus
        self.sample_hz = sample_hz
        self.sample_period = 1.0 / sample_hz
        self.window = SlidingWindow(capacity=int(sample_hz * window_seconds), sample_hz=sample_hz)
        self.extractor = FeatureExtractor(self.window, params)
        self._accumulator = 0.0
        self._pending_attacks = 0
        self._pending_hits = 0
        self._pending_dodges = 0
        self._pending_damage = 0.0
        self._last_snapshot = None
        self._subscribed_kinds = (
            EventKind.PLAYER_ATTACK,
            EventKind.PLAYER_ATTACK_HIT,
            EventKind.PLAYER_DODGE,
            EventKind.PLAYER_DAMAGED,
            EventKind.BOSS_ATTACK,
        )
        for kind in self._subscribed_kinds:
            bus.subscribe(kind, self.on_event)

    def on_event(self, ev: Event) -> None:
        if ev.kind == EventKind.PLAYER_ATTACK:
            self._pending_attacks += 1
        elif ev.kind == EventKind.PLAYER_ATTACK_HIT:
            self._pending_hits += 1
        elif ev.kind == EventKind.PLAYER_DODGE:
            self._pending_dodges += 1
        elif ev.kind == EventKind.PLAYER_DAMAGED:
            self._pending_damage += float(ev.data.get("amount", 0.0))

    def tick(self, snapshot: WorldSnapshot, dt: float) -> None:
        self._accumulator += dt
        self._last_snapshot = snapshot
        while self._accumulator >= self.sample_period:
            self._accumulator -= self.sample_period
            px, py = snapshot.player.pos
            bx, by = snapshot.boss.pos
            dx, dy = px - bx, py - by
            distance = (dx * dx + dy * dy) ** 0.5
            speed = (snapshot.player.vel[0] ** 2 + snapshot.player.vel[1] ** 2) ** 0.5
            radial = 0.0
            if distance > 1e-6:
                radial = (snapshot.player.vel[0] * dx + snapshot.player.vel[1] * dy) / distance
            near_wall = (
                px <= 80 or py <= 80 or px >= snapshot.arena_w - 80 or py >= snapshot.arena_h - 80
            )
            self.window.push(
                Sample(
                    snapshot.t,
                    distance,
                    speed,
                    self._pending_attacks,
                    self._pending_dodges,
                    self._pending_damage,
                    snapshot.boss.telegraph_active,
                    radial,
                    snapshot.boss.is_vulnerable,
                    74.0,
                    snapshot.arena_w,
                    snapshot.arena_h,
                    near_wall,
                    self._pending_hits,
                )
            )
            self._pending_hits = 0
            self._pending_attacks = self._pending_dodges = 0
            self._pending_damage = 0.0

    def features(self, now: float) -> FeatureVector | None:
        features = self.extractor.extract(now)
        return features if features.is_ready(self.extractor.params.min_samples_ready) else None

    def reset(self) -> None:
        self.window.clear()
        self._accumulator = 0.0
        self._pending_hits = 0
        self._pending_attacks = self._pending_dodges = 0
        self._pending_damage = 0.0
        self._last_snapshot = None

    def close(self) -> None:
        """Detach event handlers when the fight is discarded."""
        for kind in self._subscribed_kinds:
            self.bus.unsubscribe(kind, self.on_event)

    # --- debugging aid for the HUD -----------------------------------------
    def latest_counts(self) -> dict[str, float]:
        """Handy raw numbers for the debug overlay (attacks/s, dodges/s, distance)."""
        features = self.features(self.window.rows()[-1].t if len(self.window) else 0.0)
        if features is None:
            return {"attacks": 0.0, "dodges": 0.0, "distance": 0.0}
        return {
            "attacks": features.values["attack_rate"],
            "dodges": features.values["dodge_rate"],
            "distance": features.values["avg_distance"],
        }
