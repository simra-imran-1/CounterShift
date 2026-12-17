"""Single integration seam connecting fights to telemetry and classification."""

from __future__ import annotations

from countershift.core.events import EventBus, ev_style_update
from countershift.core.types import PlayerStyle, WorldSnapshot
from countershift.modeling.style_classifier import (
    ClassifierFactory,
    SmoothedStyleEstimator,
    StyleEstimate,
)
from countershift.telemetry.behavior_tracker import BehaviorTracker
from countershift.telemetry.features import FEATURE_NAMES, FeatureParams, FeatureVector


class Observation:
    """Live telemetry and classifier-backed ``StyleSource``.

    ``Fight`` calls :meth:`on_tick` before the AI controller on every simulation
    step. The controller can therefore call :meth:`update` in the same step and
    receive the latest stable estimate without running a second sampler.
    """

    def __init__(
        self,
        cfg,
        *,
        bus: EventBus,
        classifier=None,
        logger=None,
        style_true: str = "",
        session: str | None = None,
    ) -> None:
        self.cfg = cfg
        self.bus = bus
        self.logger = logger
        self.style_true = style_true
        self.tracker = BehaviorTracker(
            bus,
            float(cfg.get("telemetry.sample_hz", 20)),
            float(cfg.get("telemetry.window_seconds", 6)),
            FeatureParams.from_config(cfg),
        )
        inner = classifier or ClassifierFactory.build(cfg.get("modeling.classifier", "auto"), cfg)
        if hasattr(inner, "manual_mode"):
            selected_session = session or str(cfg.get("modeling.session", "bot"))
            if selected_session not in {"bot", "human"}:
                raise ValueError("modeling.session must be 'bot' or 'human'")
            inner.manual_mode = selected_session == "human"
        self.classifier_name = getattr(
            inner, "_classifier_name", cfg.get("modeling.classifier", "rule")
        )
        smooth = cfg.get("modeling.smoothing", {}) or {}
        self.estimator = SmoothedStyleEstimator(inner, int(smooth.get("k", 3)), int(smooth.get("n", 5)), float(smooth.get("confidence_floor", 0.55)), int(smooth.get("defensive_k", smooth.get("k", 3))))
        self._warmup_seconds = float(cfg.get("modeling.warmup_exclude_seconds", 4.0))
        self.style = PlayerStyle.UNKNOWN
        self.confidence = 0.0
        self.hold_time = 0.0
        self.estimate = StyleEstimate(PlayerStyle.UNKNOWN, 0.0, {}, {})
        self.last_features = self._empty_features()
        self._acc = 0.0
        self._old_callback = None
        if logger:
            bus.subscribe(None, logger.log_event)

    @staticmethod
    def _empty_features() -> FeatureVector:
        return FeatureVector({name: 0.0 for name in FEATURE_NAMES}, 0.0, 0.0, 0)

    def attach(self, fight) -> None:
        self._old_callback = fight.on_telemetry_tick
        fight.on_telemetry_tick = self.on_tick

    def update(self, world: WorldSnapshot):
        """Return ``(style, stable_hold_seconds, features)`` for the controller.

        Confidence remains available as ``self.confidence`` for HUD and telemetry;
        the positional value is the stable style age used by the policy cadence.
        """
        return self.style, self.hold_time, self.last_features

    def on_tick(self, snap, dt) -> None:
        if self._old_callback:
            self._old_callback(snap, dt)
        self.tracker.tick(snap, dt)
        self._acc += dt
        if snap.t < self._warmup_seconds:
            # Keep collecting telemetry, but do not classify the unreliable
            # opening seconds of a fight.
            self._acc = 0.0
            return
        interval = float(self.cfg.get("modeling.classify_interval", 0.5))
        if self._acc < interval:
            return
        self._acc -= interval
        fv = self.tracker.features(snap.t)
        if fv is None:
            return

        self.last_features = fv
        before = self.estimator.stable_style
        self.estimate = self.estimator.update(fv)
        self.style = self.estimator.stable_style
        self.confidence = self.estimate.confidence
        self.hold_time = self.estimator.hold_time
        if self.style != before:
            self.bus.emit(ev_style_update(snap.t, self.style, self.confidence, fv.values))
        if self.logger:
            self.logger.log_features(
                fv,
                snap.boss.mode.value,
                self.style.value,
                style_conf=self.confidence,
                player_hp=snap.player.hp,
                boss_hp=snap.boss.hp,
            )

    def latest_counts(self) -> dict[str, float]:
        return self.tracker.latest_counts()

    def reset(self) -> None:
        """Clear all per-fight observation state."""
        self.tracker.reset()
        self.estimator.reset()
        self.style = PlayerStyle.UNKNOWN
        self.confidence = 0.0
        self.hold_time = 0.0
        self.estimate = StyleEstimate(PlayerStyle.UNKNOWN, 0.0, {}, {})
        self.last_features = self._empty_features()
        self._acc = 0.0

    def detach(self) -> None:
        """Detach telemetry handlers when its fight is replaced."""
        self.tracker.close()
        if self.logger:
            self.bus.unsubscribe(None, self.logger.log_event)
        self._old_callback = None

    def close(self, outcome=None) -> None:
        if self.logger:
            self.logger.close(outcome or {})

    def update_outcome(self, **fields) -> None:
        if self.logger:
            self.logger.update_outcome(**fields)
