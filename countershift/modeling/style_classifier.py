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

import numpy as np

from countershift.core.types import PlayerStyle
from countershift.telemetry.features import FeatureVector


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
        raise NotImplementedError("RuleClassifier.predict")

    def save(self, path: str) -> None:
        raise NotImplementedError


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
        raise NotImplementedError

    def predict(self, features: FeatureVector) -> StyleEstimate:
        raise NotImplementedError

    def save(self, path: str) -> None:
        raise NotImplementedError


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
        raise NotImplementedError

    def predict(self, features: FeatureVector) -> StyleEstimate:
        raise NotImplementedError

    def save(self, path: str) -> None:
        raise NotImplementedError

    @classmethod
    def load(cls, path: str) -> "SupervisedClassifier":
        raise NotImplementedError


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

    def update(self, features: FeatureVector) -> StyleEstimate:
        raise NotImplementedError

    @property
    def stable_style(self) -> PlayerStyle:
        raise NotImplementedError

    @property
    def hold_time(self) -> float:
        raise NotImplementedError


class ClassifierFactory:
    """Builds the classifier named in config (``modeling.classifier``)."""

    @staticmethod
    def build(kind: str, cfg=None) -> StyleClassifier:  # noqa: ANN001
        raise NotImplementedError("ClassifierFactory.build")
