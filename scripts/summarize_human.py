"""Summarize recorded human sessions produced by the playable app."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("directory", nargs="?", default="data/fights")
    args = ap.parse_args()
    root = Path(args.directory)
    sessions = sorted(
        path for path in root.rglob("samples.csv") if path.parent.joinpath("manifest.json").exists()
    )
    if not sessions:
        print(f"No recorded sessions found under {root}")
        return 0
    for samples in sessions:
        manifest = json.loads(samples.parent.joinpath("manifest.json").read_text(encoding="utf-8"))
        frame = pd.read_csv(samples)
        print(f"\n{manifest.get('fight_id', samples.parent.name)}")
        print("feature means:")
        features = [
            c
            for c in (
                "avg_distance",
                "attack_rate",
                "approach_frac",
                "retreat_frac",
                "engage_frac",
                "retreat_after_attack",
                "corner_frac",
            )
            if c in frame
        ]
        print(frame[features].mean().to_string() if features else "  no feature rows")
        if "style_pred" in frame:
            print("style timeline:", " -> ".join(frame["style_pred"].astype(str).drop_duplicates()))
        if "boss_mode" in frame:
            print("mode timeline:", " -> ".join(frame["boss_mode"].astype(str).drop_duplicates()))
        outcome = manifest.get("outcome", {})
        print("outcome:", outcome.get("outcome", outcome))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
