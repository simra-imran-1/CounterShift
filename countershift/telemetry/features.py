"""The feature vector: definition, schema, normalisation, and serialisation.

WHY THIS EXISTS
    This file is the *contract with the classifier*. If we ever change what a feature
    means, previously trained models and saved Q-tables become invalid — so the schema
    carries a version number and the definition of every feature is written down once,
    here, in prose + code.

THE PROPOSAL'S FOUR FEATURES (v1, must-have)
    1. avg_distance      mean distance to boss over the window, in px
    2. attack_rate       player attacks per second over the window
    3. dodge_rate        player dodges per second over the window
    4. idle_ratio        fraction of window time the player was (near) stationary

FEATURES WE ADD FOR SEPARABILITY (v1.1, cheap and they fix known confusions)
    5. closing_speed     mean rate of change of distance, px/s (negative = closing in)
    6. range_volatility  std-dev of distance (separates "orbit at mid range" from
                         "committed rush" — both can share a mean distance)
    7. attack_after_telegraph_rate
                         how often the player attacks within X s of a boss telegraph
                         (this is the single best discriminator of "punishes openings")
    8. dodge_on_telegraph_ratio
                         fraction of boss telegraphs answered with a dodge
    9. damage_taken_rate damage taken per second (proxy for recklessness)
   10. hit_and_run_index  fraction of attacks immediately followed by a retreat
                          (burst -> back off). This is what makes AGG vs H&R separable.
   11. distance_anomaly / engagement entropy (v2)
                         15-bin arena-zone occupancy histogram + entropy: "camper in a
                         corner" vs "orbiting" have the same mean distance but very
                         different distributions.

NORMALISATION
    Features are logged raw (for analysis) and normalised (for the model) with stats
    fitted on the *bot corpus*, then frozen into ``models/scaler.json``. Never fit the
    scaler inside a live fight.

STATUS: STUB — schema agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass, field

FEATURE_SCHEMA_VERSION = "1.2.0"

#: Ordered names of the v1 production feature vector (order == model input order).
FEATURE_NAMES: tuple[str, ...] = (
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

#: Unit + human explanation per feature — rendered into docs and the HUD tooltip.
FEATURE_DOCS: dict[str, str] = {
    "avg_distance": "Mean player-boss distance over the window (px).",
    "attack_rate": "Player attacks started per second.",
    "dodge_rate": "Player dodges started per second.",
    "idle_ratio": "Fraction of window samples where speed < idle_eps.",
    "closing_speed": "Mean d(distance)/dt (px/s); negative = closing in.",
    "range_volatility": "Std-dev of distance (px); high = darting in/out.",
    "attack_after_telegraph_rate": (
        "Attacks within reaction window of a boss telegraph, per telegraph."
    ),
    "dodge_on_telegraph_ratio": "Share of boss telegraphs answered with a dodge.",
    "damage_taken_rate": "Damage taken per second.",
    "hit_and_run_index": "Share of attacks followed by a retreat within N seconds.",
    "approach_frac": "Moving samples directed toward the boss.",
    "retreat_frac": "Moving samples directed away from the boss.",
    "engage_frac": "Samples inside 1.5 times melee range.",
    "attacks_per_approach": "Attacks started per approach episode.",
    "punish_attack_ratio": "Attacks launched during a punish window.",
    "retreat_after_attack": "Attacks followed by directional retreat.",
    "corner_frac": "Samples close to an arena wall.",
}


@dataclass(slots=True)
class FeatureVector:
    """Raw feature values for one window + provenance for debugging."""

    values: dict[str, float]
    window_start: float
    window_end: float
    samples: int
    schema_version: str = FEATURE_SCHEMA_VERSION

    def as_ordered(self) -> list[float]:
        """Values in ``FEATURE_NAMES`` order — the only form a model may consume."""
        return [float(self.values[name]) for name in FEATURE_NAMES]

    def is_ready(self, min_samples: int = 20) -> bool:
        """False during warm-up; the classifier must return UNKNOWN until ready."""
        return self.samples >= min_samples

    def to_row(self) -> dict[str, float | int | str]:
        """Flat dict for the CSV/Parquet corpus."""
        row: dict[str, float | int | str] = {
            "t": float(self.window_end),
            "window_start": float(self.window_start),
            "window_end": float(self.window_end),
            "samples": int(self.samples),
        }
        row.update({name: float(self.values[name]) for name in FEATURE_NAMES})
        row["schema_version"] = self.schema_version
        return row


@dataclass
class Normaliser:
    """Feature scaling (z-score or min-max), fitted on the bot corpus and frozen.

    TODO(build):
        * ``fit(rows)`` -> mean/std per feature, clip at +-3 sigma
        * ``transform(features) -> list[float]``
        * ``save(path)`` / ``load(path)`` -> JSON, versioned with FEATURE_SCHEMA_VERSION
    """

    kind: str = "zscore"
    mean: dict[str, float] = field(default_factory=dict)
    std: dict[str, float] = field(default_factory=dict)

    def fit(self, rows: list[dict[str, float]]) -> None:
        if not rows:
            raise ValueError("cannot fit a normaliser on empty data")
        for name in FEATURE_NAMES:
            vals = [float(row[name]) for row in rows]
            mean = sum(vals) / len(vals)
            variance = sum((value - mean) ** 2 for value in vals) / len(vals)
            self.mean[name] = mean
            self.std[name] = max(variance**0.5, 1e-6)

    def transform(self, features: FeatureVector) -> list[float]:
        if set(self.mean) != set(FEATURE_NAMES) or set(self.std) != set(FEATURE_NAMES):
            raise RuntimeError("normaliser has not been fitted")
        return [
            max(-3.0, min(3.0, (value - self.mean[name]) / self.std[name]))
            for name, value in zip(FEATURE_NAMES, features.as_ordered(), strict=False)
        ]

    def fit_array(self, values) -> None:
        import numpy as np

        array = np.asarray(values, dtype=float)
        if array.ndim != 2 or array.shape[1] != len(FEATURE_NAMES):
            raise ValueError("expected an array with one column per feature")
        self.mean = {name: float(array[:, i].mean()) for i, name in enumerate(FEATURE_NAMES)}
        self.std = {
            name: max(float(array[:, i].std()), 1e-6) for i, name in enumerate(FEATURE_NAMES)
        }

    def transform_array(self, values):
        import numpy as np

        if not self.mean or not self.std:
            raise RuntimeError("normaliser has not been fitted")
        array = np.asarray(values, dtype=float)
        mean_values = np.array([self.mean[name] for name in FEATURE_NAMES])
        std_values = np.array([self.std[name] for name in FEATURE_NAMES])
        return np.clip((array - mean_values) / std_values, -3.0, 3.0)

    def save(self, path) -> None:
        import json
        from pathlib import Path

        Path(path).write_text(
            json.dumps(
                {
                    "kind": self.kind,
                    "schema_version": FEATURE_SCHEMA_VERSION,
                    "feature_names": list(FEATURE_NAMES),
                    "mean": self.mean,
                    "std": self.std,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path):
        import json

        from countershift.persistence.store import SchemaMismatchError

        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        if (
            data.get("schema_version") != FEATURE_SCHEMA_VERSION
            or tuple(data.get("feature_names", ())) != FEATURE_NAMES
        ):
            raise SchemaMismatchError("feature schema mismatch")
        return cls(data.get("kind", "zscore"), data["mean"], data["std"])


# --------------------------------------------------------------------------- #
# Tuning constants referenced by the extractor
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class FeatureParams:
    """Window + threshold constants. Mirrors ``config.telemetry`` in code form.

    TODO(build): keep this and the YAML in sync via a test that asserts equality, so a
    YAML-only edit can never silently change feature semantics.
    """

    window_seconds: float = 6.0  # sliding window length
    sample_hz: float = 20.0  # resample rate into the ring buffer
    idle_speed_eps: float = 25.0  # px/s below which the player is "idle"
    telegraph_reaction_window: float = 0.35
    hit_and_run_retreat_window: float = 0.80
    min_samples_ready: int = 20  # ~1 s of window at 20 Hz
    retreat_min_speed: float = 60.0

    @classmethod
    def from_config(cls, cfg):
        if hasattr(cfg, "get"):
            telemetry = (
                cfg.section("telemetry") if hasattr(cfg, "section") else cfg.get("telemetry", cfg)
            )
            get = telemetry.get
        else:
            telemetry = cfg.get("telemetry", cfg)
            get = telemetry.get
        return cls(
            window_seconds=float(get("window_seconds", 6.0)),
            sample_hz=float(get("sample_hz", 20.0)),
            idle_speed_eps=float(get("idle_speed_eps", 25.0)),
            telegraph_reaction_window=float(get("telegraph_reaction_window", 0.35)),
            hit_and_run_retreat_window=float(get("hit_and_run_retreat_window", 0.8)),
            min_samples_ready=int(get("min_samples_ready", 20)),
            retreat_min_speed=float(get("retreat_min_speed", 60.0)),
        )
