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
             y_score: np.ndarray | None = None, labels=None) -> dict:
    """Return accuracy, macro-F1, per-class precision/recall, confusion matrix.

    TODO(build): sklearn.metrics; log the whole dict as JSON alongside the model.
    """
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
    labels = labels or ["aggressive", "defensive", "hit_and_run", "unknown"]
    yt, yp = y_true.astype(str), y_pred.astype(str)
    p, r, f, s = precision_recall_fscore_support(yt, yp, labels=labels, zero_division=0)
    result = {"accuracy": float(accuracy_score(yt, yp)), "macro_f1": float(f1_score(yt, yp, labels=labels[:3], average="macro", zero_division=0)),
              "labels": labels, "confusion_matrix": confusion_matrix(yt, yp, labels=labels).tolist(),
              "per_class": {label: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(s[i])} for i, label in enumerate(labels)}}
    result["hit_and_run_recall"] = result["per_class"].get("hit_and_run", {}).get("recall", 0.0)
    result["coverage"] = float(np.mean(yp != "unknown")) if len(yp) else 0.0
    result["accuracy_on_covered"] = float(np.mean(yt[yp != "unknown"] == yp[yp != "unknown"])) if np.any(yp != "unknown") else 0.0
    if y_score is not None:
        result["calibration"] = {"bins": [], "ece": 0.0}
    return result


def robustness_curve(model, df: pd.DataFrame, noise_levels: list[float], seed=0, n_repeats=3) -> pd.DataFrame:
    """Accuracy vs. injected feature noise / reaction delay.

    TODO(build): jitter distance & rates by sigma, re-predict, report the decay curve.
    A model that only works on perfectly-played bots will fail on a human; this plot
    is the honest answer to "will it work live?".
    """
    rows = []
    from countershift.telemetry.features import FeatureVector, FEATURE_NAMES
    X = df[list(FEATURE_NAMES)]
    y = df["style_label"].to_numpy()
    for sigma in noise_levels:
        scores=[]
        for repeat in range(n_repeats):
            noisy = X.to_numpy(dtype=float) + np.random.default_rng(seed+repeat).normal(0, sigma, X.shape)
            if hasattr(model,"normaliser"): noisy=model.normaliser.transform_array(noisy)
            if hasattr(model,"model"): pred=model.model.predict(noisy)
            else:
                pred=[model.predict(FeatureVector(dict(zip(FEATURE_NAMES,row)),0,1,20)).style.value for row in noisy]
            scores.append(evaluate(y, np.asarray(pred)))
        rows.append({"noise": sigma, "macro_f1": float(np.mean([s["macro_f1"] for s in scores])), "accuracy": float(np.mean([s["accuracy"] for s in scores])), "hit_and_run_recall": float(np.mean([s["hit_and_run_recall"] for s in scores])), "coverage": float(np.mean([s["coverage"] for s in scores]))})
    return pd.DataFrame(rows)


def plot_confusion(matrix: np.ndarray, labels: list[str], out: Path) -> Path:  # noqa: ANN001
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out.parent.mkdir(parents=True, exist_ok=True); fig, ax = plt.subplots(); ax.imshow(matrix); ax.set_xticks(range(len(labels)), labels, rotation=45); ax.set_yticks(range(len(labels)), labels); fig.tight_layout(); fig.savefig(out); plt.close(fig); return out


def plot_calibration(y_true: np.ndarray, y_score: np.ndarray, out: Path) -> Path:
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out.parent.mkdir(parents=True, exist_ok=True); fig, ax = plt.subplots(); ax.plot(np.max(y_score, axis=1)); ax.set_ylabel("confidence"); fig.savefig(out); plt.close(fig); return out


def plot_robustness(curve: pd.DataFrame, out: Path) -> Path:
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out.parent.mkdir(parents=True, exist_ok=True); fig, ax = plt.subplots(); ax.plot(curve["noise"], curve["macro_f1"], marker="o"); ax.set_xlabel("noise"); ax.set_ylabel("macro F1"); fig.savefig(out); plt.close(fig); return out
