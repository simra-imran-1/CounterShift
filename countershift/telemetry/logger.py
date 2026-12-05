"""Fight logging: events + per-sample features + run manifest, all to disk.

WHY THIS EXISTS
    Evaluation ("hundreds of fights") is only as good as the data it produces. This
    module defines the on-disk contract so analysis scripts, notebooks, and the report
    can be written against a stable schema.

OUTPUT LAYOUT (one fight)
    data/fights/<run_id>/<fight_id>/
        manifest.json     config hash, seed, boss policy, bot kind, versions, timestamps
        events.csv        one row per Event (kind, t, payload_json)
        samples.csv       one row per FeatureVector (+ boss mode, style label at that t)
        outcome.json      Outcome, duration, damage dealt/taken, mode-switch count

OUTPUT LAYOUT (a sweep)
    data/sweeps/<run_id>/index.csv   one row per fight: seed, policy, bot, outcome, duration

IMPLEMENTATION NOTES
    * Buffered writers, flush every N rows; a swept run must not open/close per row.
    * Column order comes from ``FeatureVector.to_row()`` key order (Python dicts are
      ordered) so pandas reads it without schema hints.
    * Never write partial files: write to ``.tmp`` then rename on close.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from countershift.core.events import Event
from countershift.telemetry.features import FeatureVector


class FightLogger:
    """Appends one fight's events/samples/outcome to a directory.

    TODO(build):
        * ``__init__(out_dir, fight_id, manifest)`` -> create dirs, open writers
        * ``log_event(ev)``, ``log_features(fv, boss_mode, style)``
        * ``close(outcome)`` -> flush, rename .tmp files, write outcome.json
    """

    def __init__(self, out_dir: Path, fight_id: str, manifest: dict) -> None:
        self.out_dir = out_dir
        self.fight_id = fight_id
        self.manifest = manifest

    def log_event(self, ev: Event) -> None:
        raise NotImplementedError

    def log_features(self, fv: FeatureVector, boss_mode: str, style: str) -> None:
        raise NotImplementedError

    def close(self, outcome: dict) -> None:
        raise NotImplementedError


class SweepIndex:
    """Running index for a multi-fight evaluation sweep.

    TODO(build):
        * ``add(fight_id, row: dict)``
        * ``flush()`` -> index.csv
        * ``summary()`` -> groupby(policy, bot) aggregates: win rate, mean duration,
          mean time-to-converge (adaptation speed)
    """

    def __init__(self, out_dir: Path) -> None:
        self.out_dir = out_dir

    def add(self, fight_id: str, row: dict) -> None:
        raise NotImplementedError

    def frame(self) -> pd.DataFrame:
        raise NotImplementedError

    def flush(self) -> Path:
        raise NotImplementedError
