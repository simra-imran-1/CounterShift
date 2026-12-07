"""Single integration seam connecting fights to telemetry and classification."""
from __future__ import annotations
from countershift.core.events import EventBus, ev_style_update
from countershift.core.types import PlayerStyle
from countershift.modeling.style_classifier import ClassifierFactory, SmoothedStyleEstimator, StyleEstimate
from countershift.telemetry.behavior_tracker import BehaviorTracker
from countershift.telemetry.features import FeatureParams

class Observation:
    def __init__(self, cfg, *, bus, classifier=None, logger=None, style_true=""):
        self.cfg, self.bus, self.logger, self.style_true = cfg, bus, logger, style_true
        self.tracker = BehaviorTracker(bus, float(cfg.get("telemetry.sample_hz", 20)), float(cfg.get("telemetry.window_seconds", 6)), FeatureParams.from_config(cfg))
        inner = classifier or ClassifierFactory.build(cfg.get("modeling.classifier", "rule"), cfg)
        smooth = cfg.get("modeling.smoothing", {}) or {}
        self.estimator = SmoothedStyleEstimator(inner, int(smooth.get("k", 3)), int(smooth.get("n", 5)), float(smooth.get("confidence_floor", .55)))
        self.style = PlayerStyle.UNKNOWN; self.confidence = 0.0; self.hold_time = 0.0
        self.estimate = StyleEstimate(PlayerStyle.UNKNOWN, 0.0, {}, {})
        self._acc = 0.0; self._old_callback = None
        if logger: bus.subscribe(None, logger.log_event)
    def attach(self, fight):
        self._old_callback = fight.on_telemetry_tick
        fight.on_telemetry_tick = self.on_tick
    def on_tick(self, snap, dt):
        if self._old_callback: self._old_callback(snap, dt)
        self.tracker.tick(snap, dt); self._acc += dt
        interval = float(self.cfg.get("modeling.classify_interval", .5))
        if self._acc < interval: return
        self._acc = 0.0; fv = self.tracker.features(snap.t)
        if fv is None: return
        before = self.estimator.stable_style; self.estimate = self.estimator.update(fv)
        self.style = self.estimator.stable_style; self.confidence = self.estimate.confidence; self.hold_time = self.estimator.hold_time
        if self.style != before: self.bus.emit(ev_style_update(snap.t, self.style, self.confidence, fv.values))
        if self.logger: self.logger.log_features(fv, snap.boss.mode.value, self.style.value)
    def latest_counts(self): return self.tracker.latest_counts()
    def close(self, outcome=None):
        if self.logger: self.logger.close(outcome or {})
