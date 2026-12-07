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
import csv, json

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
        self.path = out_dir / fight_id
        self.path.mkdir(parents=True, exist_ok=True)
        self._events = []
        self._samples = []

    def log_event(self, ev: Event) -> None:
        self._events.append({"t": ev.t, "kind": ev.kind.value,
                             "actor": ev.data.get("target", ev.data.get("source", "system")),
                             "mode": ev.data.get("mode", self.manifest.get("boss_mode", "")),
                             "amount": ev.data.get("amount", ""),
                             "data_json": json.dumps(ev.data, sort_keys=True)})

    def log_features(self, fv: FeatureVector, boss_mode: str, style: str) -> None:
        row = fv.to_row(); row.update({"boss_mode": str(boss_mode), "style_pred": str(style),
                                       "style_true": self.manifest.get("style_true", ""),
                                       "dist": float(fv.values.get("avg_distance", 0.0))})
        self._samples.append(row)

    def close(self, outcome: dict) -> None:
        (self.path / "manifest.json").write_text(json.dumps(self.manifest, indent=2, default=str), encoding="utf-8")
        for name, rows in (("events.csv", self._events), ("samples.csv", self._samples)):
            if rows:
                with (self.path / name).open("w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
            else: (self.path / name).write_text("", encoding="utf-8")
        (self.path / "outcome.json").write_text(json.dumps(outcome, indent=2, default=str), encoding="utf-8")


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
        self._rows = []

    def add(self, fight_id: str, row: dict) -> None:
        value = dict(row); value["fight_id"] = fight_id; self._rows.append(value)

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self._rows)

    def flush(self) -> Path:
        self.out_dir.mkdir(parents=True, exist_ok=True); path = self.out_dir / "index.csv"
        frame = self.frame(); frame.to_csv(path, index=False); return path
