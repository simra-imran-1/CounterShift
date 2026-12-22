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

STATUS: implemented threshold and Naive Bayes classifiers.
"""

from __future__ import annotations

import json
from collections import deque
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from countershift.core.types import PlayerStyle
from countershift.telemetry.features import (
    FEATURE_SCHEMA_VERSION,
    FeatureVector,
    Normaliser,
)


class ClassifierNotFittedError(RuntimeError):
    """Raised when a configured learned classifier has no compatible artifact."""


class HumanRobustClassifier:
    """Use a trained model while preserving an obvious close-range rush read.

    The corpus contains seeded bots, not human sessions.  A human can attack
    frequently and still retreat briefly between swings, which makes a pure
    learned prediction look like HIT_AND_RUN.  This narrow evidence override is
    deliberately limited to simultaneous high attack, approach, and engagement
    signals; ordinary kiting remains learned-model territory.
    """

    def __init__(self, learned, thresholds: dict[str, float] | None = None) -> None:
        self.learned = learned
        self.thresholds = thresholds or {}
        self.manual_mode = False
        self._classifier_name = "gnb"

    def fit(self, features: np.ndarray, y: np.ndarray | None = None):
        self.learned.fit(features, y)
        return self

    def predict(self, features: FeatureVector) -> StyleEstimate:
        estimate = self.learned.predict(features)
        if not features.is_ready():
            return estimate
        values = features.values
        attack_rate = float(values.get("attack_rate", 0.0))
        approach = float(values.get("approach_frac", 0.0))
        engage = float(values.get("engage_frac", 0.0))
        distance = float(values.get("avg_distance", float("inf")))
        retreat_after_attack = max(
            float(values.get("hit_and_run_index", 0.0)),
            float(values.get("retreat_after_attack", 0.0)),
        )
        if self.manual_mode:
            idle = float(values.get("idle_ratio", 0.0))
            hit_and_run = self.thresholds.get("human_hit_and_run", 0.25)
            # Human play is out-of-distribution for the bot-trained artifact.
            # Prefer the interpretable live signals for that one session type.
            if attack_rate < self.thresholds.get("human_hit_and_run_min_attack_rate", 0.25):
                retreat = float(values.get("retreat_frac", 0.0))
                if (
                    retreat >= self.thresholds.get("human_passive_retreat_frac", 0.5)
                    or idle >= self.thresholds.get("human_passive_idle", 0.80)
                    or distance >= self.thresholds.get("human_passive_distance", 200.0)
                ):
                    return StyleEstimate(
                        PlayerStyle.DEFENSIVE,
                        0.70,
                        {PlayerStyle.DEFENSIVE: 0.70, PlayerStyle.UNKNOWN: 0.30},
                        {**values, "human_passive_defensive_override": 1.0},
                    )
                return StyleEstimate(
                    PlayerStyle.UNKNOWN,
                    0.0,
                    {style: 0.0 for style in PlayerStyle},
                    {**values, "human_no_attack_override": 1.0},
                )
            # Swinging at the air from range is not an attack style. A player who really
            # steps in (approaches and gets close) keeps their label even if they miss.
            hit_ratio = float(values.get("attack_hit_ratio", 1.0))
            if (
                hit_ratio < self.thresholds.get("human_min_hit_ratio", 0.10)
                and approach < 0.80
                and (engage < 0.10 or approach < 0.25)
            ):
                return StyleEstimate(
                    PlayerStyle.DEFENSIVE,
                    0.75,
                    {PlayerStyle.DEFENSIVE: 0.75, PlayerStyle.UNKNOWN: 0.25},
                    {**values, "human_no_contact_override": 1.0},
                )
            if (
                attack_rate >= self.thresholds.get("human_aggressive_attack_rate", 1.5)
                and distance <= self.thresholds.get("human_aggressive_distance", 190.0)
                and (approach >= 0.25 or engage >= 0.45)
                and retreat_after_attack < hit_and_run
            ):
                confidence = 0.75 + 0.25 * min(1.0, attack_rate / 3.0)
                return StyleEstimate(
                    PlayerStyle.AGGRESSIVE,
                    confidence,
                    {PlayerStyle.AGGRESSIVE: confidence, PlayerStyle.UNKNOWN: 1.0 - confidence},
                    {**values, "human_aggressive_override": 1.0},
                )
            if retreat_after_attack >= hit_and_run:
                # Backing away after a swing is shared by two styles. Hit-and-run
                # players step in to attack; defensive players hold their ground or
                # keep backing off and only swing when the boss reaches them.
                backs_off = approach < self.thresholds.get("human_defensive_approach", 0.10)
                if (
                    idle >= self.thresholds.get("human_defensive_idle", 0.40)
                    or (
                        backs_off
                        and attack_rate
                        >= self.thresholds.get("human_defensive_attack_rate", 1.0)
                    )
                ):
                    return StyleEstimate(
                        PlayerStyle.DEFENSIVE,
                        0.75,
                        {PlayerStyle.DEFENSIVE: 0.75, PlayerStyle.UNKNOWN: 0.25},
                        {**values, "human_defensive_override": 1.0},
                    )
                confidence = 0.65 + 0.35 * min(1.0, retreat_after_attack / 0.35)
                return StyleEstimate(
                    PlayerStyle.HIT_AND_RUN,
                    confidence,
                    {PlayerStyle.HIT_AND_RUN: confidence, PlayerStyle.UNKNOWN: 1.0 - confidence},
                    {**values, "human_hit_and_run_override": 1.0},
                )
        # Retreating movement alone is not hit-and-run.  That label requires
        # repeated attack attempts in the live window; otherwise a player who
        # simply keeps running is either defensive or still unknown.
        if (
            estimate.style == PlayerStyle.HIT_AND_RUN
            and attack_rate < self.thresholds.get("human_hit_and_run_min_attack_rate", 0.25)
        ):
            if distance >= self.thresholds.get("defensive_distance", 250.0):
                return StyleEstimate(
                    PlayerStyle.DEFENSIVE,
                    0.70,
                    {PlayerStyle.DEFENSIVE: 0.70, PlayerStyle.UNKNOWN: 0.30},
                    {**values, "human_no_attack_override": 1.0},
                )
            return StyleEstimate(
                PlayerStyle.UNKNOWN,
                0.0,
                {style: 0.0 for style in PlayerStyle},
                {**values, "human_no_attack_override": 1.0},
            )
        strong_rush = (
            attack_rate >= self.thresholds.get("human_aggressive_attack_rate", 1.5)
            and approach >= self.thresholds.get("human_aggressive_approach", 0.30)
            and engage >= self.thresholds.get("human_aggressive_engage", 0.45)
            and distance <= self.thresholds.get("human_aggressive_distance", 190.0)
        )
        if strong_rush and estimate.style != PlayerStyle.AGGRESSIVE:
            confidence = 0.75 + 0.25 * min(1.0, attack_rate / 3.0)
            scores = {style: 0.0 for style in PlayerStyle}
            scores[PlayerStyle.AGGRESSIVE] = confidence
            scores[PlayerStyle.UNKNOWN] = 1.0 - confidence
            evidence = dict(values)
            evidence["human_aggressive_override"] = 1.0
            return StyleEstimate(PlayerStyle.AGGRESSIVE, confidence, scores, evidence)
        return estimate

    def save(self, path: str) -> None:
        self.learned.save(path)


# --------------------------------------------------------------------------- #
# Interface
# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class StyleEstimate:
    """Classifier output for one window."""

    style: PlayerStyle
    confidence: float  # 0..1
    scores: dict[PlayerStyle, float]  # full belief over styles
    evidence: dict[str, float]  # which features drove it (HUD/debug)


class StyleClassifier(Protocol):
    """Fits on windows, predicts a style with confidence."""

    def fit(self, features: np.ndarray, y: np.ndarray | None = None) -> StyleClassifier: ...

    def predict(self, features: FeatureVector) -> StyleEstimate: ...

    def save(self, path: str) -> None: ...

    @classmethod
    def load(cls, path: str) -> StyleClassifier: ...


# --------------------------------------------------------------------------- #
# Tier 1 — thresholds (baseline, ships first)
# --------------------------------------------------------------------------- #
class RuleClassifier:
    """Explainable thresholds on the normalised feature vector.

    Decision rule:
        melee_pressure = attack_rate high AND avg_distance low
        if melee_pressure and hit_and_run_index < 0.35:      -> AGGRESSIVE
        elif avg_distance > 0.6 * arena_diag and attack_rate < 0.4: -> DEFENSIVE
        elif hit_and_run_index >= 0.35:                       -> HIT_AND_RUN
        else: UNKNOWN / nearest

    Confidence = distance from the deciding boundary, squashed to 0..1.
    """

    def __init__(self, thresholds: dict[str, float] | None = None) -> None:
        self.thresholds = thresholds or {}

    def fit(self, features: np.ndarray, y: np.ndarray | None = None) -> RuleClassifier:
        return self  # nothing to learn; kept for interface parity

    def predict(self, features: FeatureVector) -> StyleEstimate:
        if not features.is_ready():
            return StyleEstimate(
                PlayerStyle.UNKNOWN, 0.0, {style: 0.0 for style in PlayerStyle}, {}
            )
        v = features.values
        scores = {style: 0.0 for style in PlayerStyle}
        hit_and_run_threshold = self.thresholds.get("hit_and_run", 0.35)
        confidence = 0.0
        approach = v.get("approach_frac", 0.0)
        retreat = v.get("retreat_frac", 0.0)
        engage = v.get("engage_frac", 0.0)
        retreat_after_attack = max(
            v.get("hit_and_run_index", 0.0), v.get("retreat_after_attack", 0.0)
        )
        if (
            v["attack_rate"] >= self.thresholds.get("aggressive_attack_rate", 1.5)
            and (
                v["avg_distance"] < self.thresholds.get("aggressive_distance", 150)
                or approach >= self.thresholds.get("aggressive_approach", 0.35)
            )
        ) and retreat_after_attack < hit_and_run_threshold:
            style = PlayerStyle.AGGRESSIVE
            attack_margin = v["attack_rate"] / max(
                self.thresholds.get("aggressive_attack_rate", 1.5), 1e-9
            )
            distance_margin = self.thresholds.get("aggressive_distance", 150) / max(
                v["avg_distance"], 1e-9
            )
            confidence = 0.5 + 0.5 * min(1.0, (attack_margin + distance_margin) / 2.0)
        elif retreat_after_attack >= hit_and_run_threshold or v.get(
            "retreat_after_attack", 0.0
        ) >= self.thresholds.get("retreat_after_attack", 0.45):
            style = PlayerStyle.HIT_AND_RUN
            margin = retreat_after_attack / max(hit_and_run_threshold, 1e-9)
            confidence = 0.5 + 0.5 * min(1.0, margin)
        elif (
            v["avg_distance"] >= self.thresholds.get("defensive_distance", 250)
            or (retreat >= self.thresholds.get("defensive_retreat", 0.35) and engage < 0.45)
        ) and v["attack_rate"] < self.thresholds.get("defensive_attack_rate", 0.8):
            style = PlayerStyle.DEFENSIVE
            distance_margin = v["avg_distance"] / max(
                self.thresholds.get("defensive_distance", 250), 1e-9
            )
            attack_margin = self.thresholds.get("defensive_attack_rate", 0.8) / max(
                v["attack_rate"], 1e-9
            )
            confidence = 0.5 + 0.5 * min(1.0, (distance_margin + attack_margin) / 2.0)
        else:
            style = PlayerStyle.UNKNOWN
        if style != PlayerStyle.UNKNOWN and confidence < self.thresholds.get("unknown_floor", 0.0):
            style, confidence = PlayerStyle.UNKNOWN, 0.0
        scores[style] = confidence
        if style != PlayerStyle.UNKNOWN:
            scores[PlayerStyle.UNKNOWN] = max(0.0, 1.0 - confidence)
        return StyleEstimate(style, confidence, scores, dict(v))

    def save(self, path: str) -> None:
        import joblib

        self.schema_version = FEATURE_SCHEMA_VERSION
        joblib.dump(self, path)

    @classmethod
    def load(cls, path):
        import joblib

        try:
            value = joblib.load(path)
            if getattr(value, "schema_version", None) not in (None, FEATURE_SCHEMA_VERSION):
                raise ValueError("classifier feature schema mismatch")
            return value
        except (ValueError, EOFError, ImportError, OSError, ModuleNotFoundError):
            # Only JSON rule artifacts use the fallback; a stale binary artifact
            # must not be silently interpreted as a JSON model.
            if str(path).lower().endswith(".json"):
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                if data.get("schema_version", FEATURE_SCHEMA_VERSION) != FEATURE_SCHEMA_VERSION:
                    raise ValueError("classifier feature schema mismatch") from None
                return cls(data.get("thresholds", {}))
            raise


# --------------------------------------------------------------------------- #
# Tier 2 — k-means (unsupervised discovery)
# --------------------------------------------------------------------------- #
class KMeansClusterClassifier:
    """Cluster windows, then *name* the clusters using the rule classifier or the
    dominant bot label inside each cluster.

    Clustering details:
        * fit k-means (k=3 for the proposal's three styles; try k=4..6 and report
          silhouette — the "we discovered 5 styles" plot is a strong report figure).
        * label each centroid by majority vote of the bot archetype in that cluster.
        * confidence = 1 - normalised distance to assigned centroid vs. nearest rival.
        * Persist with joblib alongside the label mapping.
    """

    def __init__(self, k: int = 3, seed: int = 0) -> None:
        self.k = k
        self.seed = seed

    def fit(self, features: np.ndarray, y: np.ndarray | None = None) -> KMeansClusterClassifier:
        from sklearn.cluster import KMeans

        self.normaliser = Normaliser()
        self.normaliser.fit_array(features)
        self.model = KMeans(n_clusters=self.k, random_state=self.seed, n_init=10).fit(
            self.normaliser.transform_array(features)
        )
        self.schema_version = FEATURE_SCHEMA_VERSION
        labels = [PlayerStyle.AGGRESSIVE, PlayerStyle.DEFENSIVE, PlayerStyle.HIT_AND_RUN]
        self.cluster_styles = {}
        for i in range(self.k):
            if y is not None and np.any(self.model.labels_ == i):
                vals, counts = np.unique(y[self.model.labels_ == i], return_counts=True)
                self.cluster_styles[i] = PlayerStyle(str(vals[np.argmax(counts)]))
            else:
                self.model.cluster_centers_[i]
                self.cluster_styles[i] = labels[i % len(labels)]
        return self

    def predict(self, features: FeatureVector) -> StyleEstimate:
        if not features.is_ready():
            return StyleEstimate(
                PlayerStyle.UNKNOWN, 0.0, {style: 0.0 for style in PlayerStyle}, {}
            )
        if not hasattr(self, "model"):
            return StyleEstimate(
                PlayerStyle.UNKNOWN,
                0.0,
                {style: 0.0 for style in PlayerStyle},
                {"warning": "classifier is not fitted"},
            )
        x = (
            np.asarray(self.normaliser.transform(features), dtype=float).reshape(1, -1)
            if hasattr(self, "normaliser")
            else np.asarray(features.as_ordered(), dtype=float).reshape(1, -1)
        )
        cluster = int(self.model.predict(x)[0])
        distances = self.model.transform(x)[0]
        confidence = float(1.0 / (1.0 + distances[cluster]))
        style = self.cluster_styles.get(cluster, PlayerStyle.UNKNOWN)
        return StyleEstimate(style, confidence, {style: confidence}, dict(features.values))

    def save(self, path: str) -> None:
        import joblib

        self.schema_version = FEATURE_SCHEMA_VERSION
        joblib.dump(self, path)

    @classmethod
    def load(cls, path):
        import joblib

        value = joblib.load(path)
        if getattr(value, "schema_version", None) != FEATURE_SCHEMA_VERSION:
            raise ValueError("classifier feature schema mismatch")
        return value


# --------------------------------------------------------------------------- #
# Tier 3 — supervised (best accuracy)
# --------------------------------------------------------------------------- #
class SupervisedClassifier:
    """GaussianNB (proposal mentions Naive Bayes) or RandomForest, wrapped uniformly.

    Training details:
        * ``kind: "gnb" | "rf"`` switching on config; both yield predict_proba.
        * class_weight balanced + stratified k-fold CV; report macro-F1 AND per-class
          recall, plus the confusion matrix (report figure).
        * Emphasise HIT_AND_RUN recall — it is the rarest and the one that matters most
          for the adaptation story.
    """

    def __init__(self, kind: str = "gnb", seed: int = 0, var_smoothing: float = 1e-9) -> None:
        self.kind = kind
        self.seed = seed
        self.var_smoothing = var_smoothing

    def fit(self, features: np.ndarray, y: np.ndarray | None = None) -> SupervisedClassifier:
        if y is None:
            raise ValueError("supervised classifier requires labels")
        self.normaliser = Normaliser()
        self.normaliser.fit_array(features)
        features = self.normaliser.transform_array(features)
        if self.kind == "rf":
            from sklearn.ensemble import RandomForestClassifier

            self.model = RandomForestClassifier(
                n_estimators=150, class_weight="balanced", random_state=self.seed
            )
        else:
            from sklearn.naive_bayes import GaussianNB

            self.model = GaussianNB(var_smoothing=self.var_smoothing)
        self.model.fit(features, y)
        self.schema_version = FEATURE_SCHEMA_VERSION
        return self

    def predict(self, features: FeatureVector) -> StyleEstimate:
        if not features.is_ready():
            return StyleEstimate(
                PlayerStyle.UNKNOWN, 0.0, {style: 0.0 for style in PlayerStyle}, {}
            )
        if not hasattr(self, "model"):
            return StyleEstimate(
                PlayerStyle.UNKNOWN,
                0.0,
                {style: 0.0 for style in PlayerStyle},
                {"warning": "classifier is not fitted"},
            )
        x = (
            np.asarray(self.normaliser.transform(features), dtype=float).reshape(1, -1)
            if hasattr(self, "normaliser")
            else np.asarray(features.as_ordered(), dtype=float).reshape(1, -1)
        )
        probs = self.model.predict_proba(x)[0]
        idx = int(np.argmax(probs))
        style = PlayerStyle(str(self.model.classes_[idx]))
        return StyleEstimate(
            style,
            float(probs[idx]),
            {
                PlayerStyle(str(c)): float(p)
                for c, p in zip(self.model.classes_, probs, strict=False)
            },
            dict(features.values),
        )

    def save(self, path: str) -> None:
        import joblib

        self.schema_version = FEATURE_SCHEMA_VERSION
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: str) -> SupervisedClassifier:
        import joblib

        value = joblib.load(path)
        if getattr(value, "schema_version", None) != FEATURE_SCHEMA_VERSION:
            raise ValueError("classifier feature schema mismatch")
        return value


# --------------------------------------------------------------------------- #
# Smoothing wrapper — always the last thing the game sees
# --------------------------------------------------------------------------- #
class SmoothedStyleEstimator:
    """Temporal smoothing + hysteresis over any StyleClassifier.

    Smoothing details:
        * keep a deque of the last N estimates (default N=5)
        * switch the *reported* style only when the candidate wins K of N (K=3)
          AND mean confidence > floor (0.55)
        * expose ``hold_time`` — how long the current style has been stable; the policy
          layer refuses to act on a style younger than ~0.8 s
        * this is where "the HUD flickers" bugs die. Unit-test it with synthetic
          sequences: agg,agg,def,agg,agg must NOT report defensive.
    """

    def __init__(
        self,
        inner: StyleClassifier,
        k: int = 3,
        n: int = 5,
        confidence_floor: float = 0.55,
        defensive_k: int | None = None,
    ) -> None:
        self.inner = inner
        self.k, self.n, self.confidence_floor = k, n, confidence_floor
        self.defensive_k = defensive_k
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
            required_k = self.k
            if estimate.style == PlayerStyle.DEFENSIVE and self.defensive_k is not None:
                required_k = min(self.n, max(self.k, self.defensive_k))
            if counts >= required_k and accepted:
                self._stable = estimate.style
                self._stable_confidence = (
                    0.0 if estimate.style == PlayerStyle.UNKNOWN else confidence
                )
                self._hold = 0.0
        else:
            self._hold += elapsed
            if self._stable != PlayerStyle.UNKNOWN:
                self._stable_confidence = estimate.confidence
        if self._stable == PlayerStyle.UNKNOWN:
            return StyleEstimate(self._stable, 0.0, {style: 0.0 for style in PlayerStyle}, {})
        stable_history = [item for item in self._history if item.style == self._stable]
        return StyleEstimate(
            self._stable,
            self._stable_confidence,
            {self._stable: self._stable_confidence},
            stable_history[-1].evidence if stable_history else {},
        )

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
    def build(kind: str, cfg=None) -> StyleClassifier:
        if kind == "auto":
            # The playable build should use the validated artifact when it is
            # available, while still remaining runnable from a clean checkout.
            # Explicit learned classifiers intentionally keep their strict
            # missing-artifact behaviour below.
            import warnings
            from pathlib import Path

            from countershift.core.config import repo_root

            candidates = []
            configured = cfg.get("modeling.model_path", "") if cfg is not None else ""
            if configured:
                candidates.append(Path(str(configured)))
            candidates.extend(
                [
                    Path("models/style_classifier.joblib"),
                    Path("assets/models/style_classifier.joblib"),
                ]
            )
            candidates = [
                candidate if candidate.is_absolute() else repo_root() / candidate
                for candidate in candidates
            ]
            for candidate in candidates:
                if candidate.exists():
                    try:
                        loaded = SupervisedClassifier.load(candidate)
                        return HumanRobustClassifier(
                            loaded,
                            dict(cfg.get("modeling.rule", {}) if cfg is not None else {}),
                        )
                    except (OSError, ValueError, TypeError, KeyError):
                        continue
            warnings.warn(
                "no compatible trained classifier artifact found; using rule classifier",
                RuntimeWarning,
                stacklevel=2,
            )
            fallback = ClassifierFactory.build("rule", cfg)
            fallback._classifier_name = "rule"
            return fallback
        if kind in ("rule", "rules"):
            thresholds = cfg.get("modeling.rule", {}) if cfg is not None else {}
            thresholds = dict(thresholds or {})
            if cfg is not None:
                thresholds.setdefault(
                    "unknown_floor", float(cfg.get("modeling.unknown_floor", 0.45))
                )
            classifier = RuleClassifier(thresholds)
            classifier._classifier_name = "rule"
            return classifier
        if kind == "kmeans":
            classifier = KMeansClusterClassifier()
        elif kind in ("gnb", "rf"):
            smoothing = float(
                cfg.get("modeling.supervised.var_smoothing", 1e-9)
                if cfg is not None
                else 1e-9
            )
            classifier = SupervisedClassifier(kind, var_smoothing=smoothing)
        else:
            raise ValueError(f"unknown classifier: {kind}")
        # A configured artifact is loaded at construction time, not on the first
        # live prediction.  Missing artifacts intentionally leave a safe, unfitted
        # classifier whose predictions are UNKNOWN with a diagnostic evidence field.
        artifact = (
            cfg.get("modeling.model_path", "models/style_classifier.joblib")
            if cfg is not None
            else ""
        )
        if artifact:
            from pathlib import Path

            path = Path(str(artifact))
            if path.exists():
                loader = type(classifier).load
                classifier = loader(path)
            elif not bool(cfg.get("modeling.allow_unfitted", False)):
                raise ClassifierNotFittedError(
                    f"classifier {kind!r} artifact not found at {path}; "
                    "run `python scripts/train_classifier.py`"
                )
        elif not (cfg and bool(cfg.get("modeling.allow_unfitted", False))):
            raise ClassifierNotFittedError(
                f"classifier {kind!r} has no artifact; run `python scripts/train_classifier.py`"
            )
        classifier._classifier_name = kind
        return classifier

    @staticmethod
    def build_smoothed(kind: str, cfg=None):
        smooth = cfg.get("modeling.smoothing", {}) if cfg is not None else {}
        return SmoothedStyleEstimator(
            ClassifierFactory.build(kind, cfg),
            int(smooth.get("k", 3)),
            int(smooth.get("n", 5)),
            float(smooth.get("confidence_floor", 0.55)),
            int(smooth.get("defensive_k", smooth.get("k", 3))),
        )
