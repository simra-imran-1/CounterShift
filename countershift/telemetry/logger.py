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

import csv
import json
import os
from datetime import datetime, timezone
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
        self.path = out_dir / fight_id
        self.path.mkdir(parents=True, exist_ok=True)
        self._closed = False
        self._event_fields = ["t", "kind", "actor", "mode", "amount", "data_json"]
        self._sample_fields = [
            "t",
            "window_start",
            "window_end",
            "samples",
            "schema_version",
            *fv_names(),
            "boss_mode",
            "style_pred",
            "style_true",
            "style_conf",
            "player_hp",
            "boss_hp",
            "dist",
        ]
        self._event_tmp = self.path / "events.csv.tmp"
        self._sample_tmp = self.path / "samples.csv.tmp"
        self._event_stream = self._event_tmp.open("w", newline="", encoding="utf-8")
        self._sample_stream = self._sample_tmp.open("w", newline="", encoding="utf-8")
        self._event_writer = csv.DictWriter(self._event_stream, fieldnames=self._event_fields)
        self._sample_writer = csv.DictWriter(
            self._sample_stream, fieldnames=self._sample_fields, extrasaction="ignore"
        )
        self._event_writer.writeheader()
        self._sample_writer.writeheader()
        self.manifest.setdefault("fight_id", fight_id)
        self.manifest.setdefault("format_version", "1")
        self.manifest.setdefault("logger", "countershift.telemetry.logger")
        self.manifest.setdefault("created", datetime.now(timezone.utc).isoformat())
        self.manifest.setdefault("feature_schema", "1.2.0")

    def log_event(self, ev: Event) -> None:
        row = {
            "t": ev.t,
            "kind": ev.kind.value,
            "actor": ev.data.get("target", ev.data.get("source", "system")),
            "mode": ev.data.get("mode", self.manifest.get("boss_mode", "")),
            "amount": ev.data.get("amount", ""),
            "data_json": json.dumps(ev.data, sort_keys=True),
        }
        self._event_writer.writerow(row)

    def log_features(
        self,
        fv: FeatureVector,
        boss_mode: str,
        style: str,
        *,
        style_conf: float = 0.0,
        player_hp: float = 0.0,
        boss_hp: float = 0.0,
    ) -> None:
        row = fv.to_row()
        row.update(
            {
                "boss_mode": str(boss_mode),
                "style_pred": str(style),
                "style_true": self.manifest.get("style_true", ""),
                "style_conf": float(style_conf),
                "player_hp": float(player_hp),
                "boss_hp": float(boss_hp),
                "dist": float(fv.values.get("avg_distance", 0.0)),
            }
        )
        self._sample_writer.writerow(row)

    def close(self, outcome: dict) -> None:
        if self._closed:
            return
        self._closed = True
        self.manifest["closed"] = datetime.now(timezone.utc).isoformat()
        self.manifest["outcome"] = dict(outcome)
        _atomic_write(self.path / "manifest.json", json.dumps(self.manifest, indent=2, default=str))
        self._event_stream.flush()
        self._sample_stream.flush()
        self._event_stream.close()
        self._sample_stream.close()
        os.replace(self._event_tmp, self.path / "events.csv")
        os.replace(self._sample_tmp, self.path / "samples.csv")
        _atomic_write(self.path / "outcome.json", json.dumps(outcome, indent=2, default=str))

    def update_outcome(self, **fields) -> None:
        """Add post-fight questionnaire fields without reopening CSV streams."""
        path = self.path / "outcome.json"
        current = {}
        if path.exists():
            current = json.loads(path.read_text(encoding="utf-8"))
        current.update(fields)
        _atomic_write(path, json.dumps(current, indent=2, default=str))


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
        value = dict(row)
        value["fight_id"] = fight_id
        self._rows.append(value)

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self._rows)

    def flush(self) -> Path:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        path = self.out_dir / "index.csv"
        frame = self.frame()
        tmp = path.with_suffix(path.suffix + ".tmp")
        frame.to_csv(tmp, index=False)
        os.replace(tmp, path)
        return path

    def summary(self) -> pd.DataFrame:
        import importlib

        summarize = importlib.import_module("countershift.evaluation.metrics").summarize
        return summarize(self.frame())


def fv_names() -> tuple[str, ...]:
    from countershift.telemetry.features import FEATURE_NAMES

    return FEATURE_NAMES


def _atomic_write(path: Path, content: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def _atomic_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def recover_logs(root: Path = Path("data/fights")) -> list[Path]:
    """Finalize logger files left behind by a process killed during a fight."""
    recovered: list[Path] = []
    if not root.exists():
        return recovered
    for directory in root.rglob("*"):
        if not directory.is_dir():
            continue
        event_tmp = directory / "events.csv.tmp"
        sample_tmp = directory / "samples.csv.tmp"
        if not event_tmp.exists() and not sample_tmp.exists():
            continue
        if event_tmp.exists() and not (directory / "events.csv").exists():
            os.replace(event_tmp, directory / "events.csv")
        elif event_tmp.exists():
            event_tmp.unlink()
        if sample_tmp.exists() and not (directory / "samples.csv").exists():
            os.replace(sample_tmp, directory / "samples.csv")
        elif sample_tmp.exists():
            sample_tmp.unlink()
        outcome = directory / "outcome.json"
        if not outcome.exists():
            _atomic_write(outcome, json.dumps({"outcome": "recovered"}, indent=2))
        recovered.append(directory)
    return recovered
