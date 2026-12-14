"""Produce a compact, reproducible feature profile for each bot and static mode."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--out", default="reports/feature_diagnosis.md")
    args = ap.parse_args()
    from countershift.core.config import load_config
    from countershift.modeling.dataset import CorpusBuilder, CorpusSpec
    from countershift.play.corpus import SimulatedCorpusRunner
    from countershift.telemetry.features import FEATURE_NAMES

    cfg = load_config("base")
    frame = CorpusBuilder().build(
        CorpusSpec(
            seed=0,
            n_fights=max(4, args.seeds * 4),
            boss_policies=("static_chase", "static_ranged", "static_shield", "static_slam"),
            difficulty=cfg.get("difficulty.default", "medium"),
        ),
        SimulatedCorpusRunner(cfg),
    )
    lines = [
        "# Feature diagnosis",
        "",
        "Generated from the same fight harness used by evaluation.",
        "",
    ]
    for (bot, policy), group in frame.groupby(["archetype", "boss_policy"]):
        lines += [
            f"## {bot} / {policy}",
            "",
            "| feature | mean | std | p10 | p50 | p90 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for name in FEATURE_NAMES:
            values = group[name].astype(float)
            lines.append(
                f"| {name} | {values.mean():.4f} | {values.std(ddof=0):.4f} | "
                f"{values.quantile(0.10):.4f} | {values.quantile(0.50):.4f} | "
                f"{values.quantile(0.90):.4f} |"
            )
        labels = (
            group["style_label"].astype(str).value_counts().to_dict() if not group.empty else {}
        )
        lines += ["", f"Raw corpus windows: {len(group)}.", f"Label histogram: {labels}"]
        lines.append("")
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
