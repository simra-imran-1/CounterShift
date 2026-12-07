"""Player-style classification: the "player modeling" half of the project.

WHY THIS EXISTS
    The proposal: threshold rules first, then k-means or Naive Bayes. Rather than pick
    one, we define a small interface with three interchangeable implementations plus an
    honest evaluation harness. The demo runs whichever wins on held-out bot data.

THE THREE TIERS (this is also the report's comparison)
    ┌────────────────┬───────────────────────────┬──────────────────────────────────┐
    │ Tier           │ How it labels             │ Role                             │
    ├────────────────┼───────────────────────────┼──────────────────────────────────┤
    │ RuleClassifier │ hand-tuned thresholds     │ guaranteed demo path, explainable │
    │ KMeansCluster  │ unsupervised on features  │ discovers styles we didn't name   │
    │ GaussianNB /   │ supervised on bot labels  │ best accuracy, needs labelled data│
    │ RandomForest   │                           │                                  │
    └────────────────┴───────────────────────────┴──────────────────────────────────┘

WHY A CLASSIFIER AT ALL, AND THE KEY TRAP
    The bots have ground-truth labels (rusher, kiter, camper, random) but a real human
    is drawn from a continuous archetype space. So the classifier is trained on noisy,
    jittered, *blended* synthetic players — not four clean clusters — otherwise it
    memorises the bots and collapses the moment a human plays. This is the single most
    likely failure mode of the whole project and belongs in the report as a limitation.

TEMPORAL SMOOTHING (mandatory, not an optimisation)
    Raw per-window labels flicker. A style is only accepted after it wins for K of the
    last N windows (default K=3 of N=5) AND the confidence exceeds a floor. Without this
    the boss visibly thrash-switches and the demo looks broken.

CALIBRATION
    Confidence should be a *probability*, not a margin. If the estimator lacks
    ``predict_proba``, wrap it (e.g. softmax over distance-to-centroid) and check
    reliability with a calibration curve. The HUD shows confidence — it should be honest.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from collections import deque
import json

import numpy as np

from countershift.core.types import PlayerStyle
from countershift.telemetry.features import FeatureVector, Normaliser, FEATURE_NAMES, FEATURE_SCHEMA_VERSION


# --------------------------------------------------------------------------- #
# Interface
# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class StyleEstimate:
    """Classifier output for one window."""

    style: PlayerStyle
    confidence: float                       # 0..1
    scores: dict[PlayerStyle, float]        # full belief over styles
    evidence: dict[str, float]              # which features drove it (HUD/debug)


class StyleClassifier(Protocol):
    """Fits on windows, predicts a style with confidence."""

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> "StyleClassifier":
        ...

    def predict(self, features: FeatureVector) -> StyleEstimate:
        ...

    def save(self, path: str) -> None:
        ...

    @classmethod
    def load(cls, path: str) -> "StyleClassifier":
        ...


# --------------------------------------------------------------------------- #
# Tier 1 — thresholds (baseline, ships first)
# --------------------------------------------------------------------------- #
class RuleClassifier:
    """Explainable thresholds on the normalised feature vector.

    TODO(build) — sketch of the intended decision (tune on bot corpus):
        melee_pressure = attack_rate high AND avg_distance low
        if melee_pressure and hit_and_run_index < 0.35:      -> AGGRESSIVE
        elif avg_distance > 0.6 * arena_diag and attack_rate < 0.4: -> DEFENSIVE
        elif hit_and_run_index >= 0.35:                       -> HIT_AND_RUN
        else: UNKNOWN / nearest

    Confidence = distance from the deciding boundary, squashed to 0..1.
    """

    def __init__(self, thresholds: dict[str, float] | None = None) -> None:
        self.thresholds = thresholds or {}

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> "RuleClassifier":
        return self           # nothing to learn; kept for interface parity

    def predict(self, features: FeatureVector) -> StyleEstimate:
        if not features.is_ready():
            return StyleEstimate(PlayerStyle.UNKNOWN, 0.0, {style: 0.0 for style in (PlayerStyle.AGGRESSIVE, PlayerStyle.DEFENSIVE, PlayerStyle.HIT_AND_RUN, PlayerStyle.UNKNOWN)}, {})
        v = features.values
        scores = {PlayerStyle.AGGRESSIVE: 0.0, PlayerStyle.DEFENSIVE: 0.0, PlayerStyle.HIT_AND_RUN: 0.0}
        hit_and_run_threshold = self.thresholds.get("hit_and_run", 0.35)
        if (v["attack_rate"] >= self.thresholds.get("aggressive_attack_rate", 1.5)
                and v["avg_distance"] < self.thresholds.get("aggressive_distance", 150)
                and v["hit_and_run_index"] < hit_and_run_threshold):
            style = PlayerStyle.AGGRESSIVE; confidence = .8
        elif v["hit_and_run_index"] >= self.thresholds.get("hit_and_run", .35):
            style = PlayerStyle.HIT_AND_RUN; confidence = .75
        elif (v["avg_distance"] >= self.thresholds.get("defensive_distance", 250)
              and v["attack_rate"] < self.thresholds.get("defensive_attack_rate", 0.8)):
            style = PlayerStyle.DEFENSIVE; confidence = .75
        else:
            style = PlayerStyle.UNKNOWN; confidence = .3
        if (style != PlayerStyle.UNKNOWN
                and confidence < self.thresholds.get("unknown_floor", 0.0)):
            style, confidence = PlayerStyle.UNKNOWN, 0.0
        scores[style] = confidence if style != PlayerStyle.UNKNOWN else 0.0
        return StyleEstimate(style, confidence, scores, dict(v))

    def save(self, path: str) -> None:
        import joblib
        joblib.dump(self, path)

    @classmethod
    def load(cls, path):
        import joblib
        try: return joblib.load(path)
        except Exception:
            with open(path, encoding="utf-8") as f: data=json.load(f)
            return cls(data.get("thresholds", {}))


# --------------------------------------------------------------------------- #
# Tier 2 — k-means (unsupervised discovery)
# --------------------------------------------------------------------------- #
class KMeansClusterClassifier:
    """Cluster windows, then *name* the clusters using the rule classifier or the
    dominant bot label inside each cluster.

    TODO(build):
        * fit k-means (k=3 for the proposal's three styles; try k=4..6 and report
          silhouette — the "we discovered 5 styles" plot is a strong report figure).
        * label each centroid by majority vote of the bot archetype in that cluster.
        * confidence = 1 - normalised distance to assigned centroid vs. nearest rival.
        * Persist with joblib alongside the label mapping.
    """

    def __init__(self, k: int = 3, seed: int = 0) -> None:
        self.k = k
        self.seed = seed

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> "KMeansClusterClassifier":
        from sklearn.cluster import KMeans
        self.normaliser=Normaliser(); self.normaliser.fit_array(X); self.model = KMeans(n_clusters=self.k, random_state=self.seed, n_init=10).fit(self.normaliser.transform_array(X))
        labels = [PlayerStyle.AGGRESSIVE, PlayerStyle.DEFENSIVE, PlayerStyle.HIT_AND_RUN]
        self.cluster_styles = {}
        for i in range(self.k):
            if y is not None and np.any(self.model.labels_ == i):
                vals, counts = np.unique(y[self.model.labels_ == i], return_counts=True)
                self.cluster_styles[i] = PlayerStyle(str(vals[np.argmax(counts)]))
            else:
                center = self.model.cluster_centers_[i]
                self.cluster_styles[i] = labels[i % len(labels)]
        return self

    def predict(self, features: FeatureVector) -> StyleEstimate:
        x = np.asarray(self.normaliser.transform(features), dtype=float).reshape(1, -1) if hasattr(self,"normaliser") else np.asarray(features.as_ordered(), dtype=float).reshape(1, -1)
        cluster = int(self.model.predict(x)[0])
        distances = self.model.transform(x)[0]
        confidence = float(1.0 / (1.0 + distances[cluster]))
        style = self.cluster_styles.get(cluster, PlayerStyle.UNKNOWN)
        return StyleEstimate(style, confidence, {style: confidence}, dict(features.values))

    def save(self, path: str) -> None:
        import joblib
        joblib.dump(self, path)

    @classmethod
    def load(cls, path):
        import joblib
        return joblib.load(path)


# --------------------------------------------------------------------------- #
# Tier 3 — supervised (best accuracy)
# --------------------------------------------------------------------------- #
class SupervisedClassifier:
    """GaussianNB (proposal mentions Naive Bayes) or RandomForest, wrapped uniformly.

    TODO(build):
        * ``kind: "gnb" | "rf"`` switching on config; both yield predict_proba.
        * class_weight balanced + stratified k-fold CV; report macro-F1 AND per-class
          recall, plus the confusion matrix (report figure).
        * Emphasise HIT_AND_RUN recall — it is the rarest and the one that matters most
          for the adaptation story.
    """

    def __init__(self, kind: str = "gnb", seed: int = 0) -> None:
        self.kind = kind
        self.seed = seed

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> "SupervisedClassifier":
        if y is None: raise ValueError("supervised classifier requires labels")
        self.normaliser=Normaliser(); self.normaliser.fit_array(X); X=self.normaliser.transform_array(X)
        if self.kind == "rf":
            from sklearn.ensemble import RandomForestClassifier
            self.model = RandomForestClassifier(n_estimators=150, class_weight="balanced", random_state=self.seed)
        else:
            from sklearn.naive_bayes import GaussianNB
            self.model = GaussianNB()
        self.model.fit(X, y)
        return self

    def predict(self, features: FeatureVector) -> StyleEstimate:
        x = np.asarray(self.normaliser.transform(features), dtype=float).reshape(1, -1) if hasattr(self,"normaliser") else np.asarray(features.as_ordered(), dtype=float).reshape(1, -1)
        probs = self.model.predict_proba(x)[0]
        idx = int(np.argmax(probs)); style = PlayerStyle(str(self.model.classes_[idx]))
        return StyleEstimate(style, float(probs[idx]), {PlayerStyle(str(c)): float(p) for c, p in zip(self.model.classes_, probs)}, dict(features.values))

    def save(self, path: str) -> None:
        import joblib
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: str) -> "SupervisedClassifier":
        import joblib
        return joblib.load(path)


# --------------------------------------------------------------------------- #
# Smoothing wrapper — always the last thing the game sees
# --------------------------------------------------------------------------- #
class SmoothedStyleEstimator:
    """Temporal smoothing + hysteresis over any StyleClassifier.

    TODO(build):
        * keep a deque of the last N estimates (default N=5)
        * switch the *reported* style only when the candidate wins K of N (K=3)
          AND mean confidence > floor (0.55)
        * expose ``hold_time`` — how long the current style has been stable; the policy
          layer refuses to act on a style younger than ~0.8 s
        * this is where "the HUD flickers" bugs die. Unit-test it with synthetic
          sequences: agg,agg,def,agg,agg must NOT report defensive.
    """

    def __init__(self, inner: StyleClassifier, k: int = 3, n: int = 5,
                 confidence_floor: float = 0.55) -> None:
        self.inner = inner
        self.k, self.n, self.confidence_floor = k, n, confidence_floor
        self._history = deque(maxlen=n)
        self._stable = PlayerStyle.UNKNOWN
        self._stable_confidence = 0.0
        self._hold = 0.0
        self._last_update_t: float | None = None

    def update(self, features: FeatureVector) -> StyleEstimate:
        estimate = self.inner.predict(features)
        self._history.append(estimate)
        if self._last_update_t is None:
            elapsed = 0.0
        else:
            elapsed = max(0.0, features.window_end - self._last_update_t)
        self._last_update_t = features.window_end
        if estimate.style != self._stable:
            counts = sum(e.style == estimate.style for e in self._history)
            confidence = sum(e.confidence for e in self._history) / len(self._history)
            # UNKNOWN is a valid safety state. It must be able to clear an old
            # label even though its confidence is intentionally below the
            # confidence floor used for positive style labels.
            accepted = estimate.style == PlayerStyle.UNKNOWN or confidence >= self.confidence_floor
            if counts >= self.k and accepted:
                self._stable = estimate.style
                self._stable_confidence = 0.0 if estimate.style == PlayerStyle.UNKNOWN else confidence
                self._hold = 0.0
        else:
            self._hold += elapsed
            if self._stable != PlayerStyle.UNKNOWN:
                self._stable_confidence = estimate.confidence
        return StyleEstimate(self._stable, self._stable_confidence,
                             estimate.scores, estimate.evidence)

    def reset(self) -> None:
        """Clear temporal state at the start of a new fight."""
        self._history.clear()
        self._stable = PlayerStyle.UNKNOWN
        self._stable_confidence = 0.0
        self._hold = 0.0
        self._last_update_t = None

    @property
    def stable_style(self) -> PlayerStyle:
        return self._stable

    @property
    def hold_time(self) -> float:
        return self._hold


class ClassifierFactory:
    """Builds the classifier named in config (``modeling.classifier``)."""

    @staticmethod
    def build(kind: str, cfg=None) -> StyleClassifier:  # noqa: ANN001
        if kind in ("rule", "rules"):
            thresholds = cfg.get("modeling.rule", {}) if cfg is not None else {}
            thresholds = dict(thresholds or {})
            if cfg is not None:
                thresholds.setdefault("unknown_floor", float(cfg.get("modeling.unknown_floor", 0.45)))
            return RuleClassifier(thresholds)
        if kind == "kmeans": return KMeansClusterClassifier()
        if kind in ("gnb", "rf"): return SupervisedClassifier(kind)
        raise ValueError(f"unknown classifier: {kind}")

    @staticmethod
    def build_smoothed(kind: str, cfg=None):
        smooth = cfg.get("modeling.smoothing", {}) if cfg is not None else {}
        return SmoothedStyleEstimator(ClassifierFactory.build(kind, cfg), int(smooth.get("k",3)), int(smooth.get("n",5)), float(smooth.get("confidence_floor",.55)))
