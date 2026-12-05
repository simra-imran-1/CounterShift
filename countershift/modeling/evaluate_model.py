"""Classifier evaluation: accuracy, confusion, calibration, and robustness.

WHY THIS EXISTS
    "The classifier works" is meaningless without numbers, and the numbers that matter
    here are not overall accuracy. They are:
      * per-class recall, especially HIT_AND_RUN (rare, decision-critical),
      * confusion between AGG and H&R (the known hard pair — same distance, different
        *temporal* pattern; this is why hit_and_run_index exists),
      * calibration (does 0.7 confidence mean 70% right?),
      * robustness to reaction delay / noise (simulate a human, not a bot).

    These produce the report figures, so the plotting functions live here too.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def evaluate(y_true: np.ndarray, y_pred: np.ndarray,
             y_score: np.ndarray | None = None) -> dict:
    """Return accuracy, macro-F1, per-class precision/recall, confusion matrix.

    TODO(build): sklearn.metrics; log the whole dict as JSON alongside the model.
    """
    raise NotImplementedError


def robustness_curve(model, df: pd.DataFrame, noise_levels: list[float]) -> pd.DataFrame:
    """Accuracy vs. injected feature noise / reaction delay.

    TODO(build): jitter distance & rates by sigma, re-predict, report the decay curve.
    A model that only works on perfectly-played bots will fail on a human; this plot
    is the honest answer to "will it work live?".
    """
    raise NotImplementedError


def plot_confusion(matrix: np.ndarray, labels: list[str], out: Path) -> Path:  # noqa: ANN001
    raise NotImplementedError


def plot_calibration(y_true: np.ndarray, y_score: np.ndarray, out: Path) -> Path:
    raise NotImplementedError


def plot_robustness(curve: pd.DataFrame, out: Path) -> Path:
    raise NotImplementedError
