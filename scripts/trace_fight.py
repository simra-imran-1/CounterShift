"""Run one deterministic fight and write a policy trace."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", default="bandit_ucb")
    ap.add_argument("--bot", default="kiter")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="reports/trace_fight.md")
    args = ap.parse_args()
    from countershift.evaluation.harness import SweepRunner, SweepSpec

    frame = SweepRunner(
        SweepSpec(
            policies=[args.policy],
            bots=[args.bot],
            seeds=[args.seed],
            save_logs=True,
            out_dir="data/trace",
        )
    ).run()
    event_files = sorted(
        [
            *Path("data/trace").glob("logs/*/events.csv"),
            *Path("data/trace").glob("*/logs/*/events.csv"),
        ],
        key=lambda item: item.stat().st_mtime,
    )
    events = pd.read_csv(event_files[-1]) if event_files else pd.DataFrame()
    if not events.empty:
        timeline = events[
            events["kind"].astype(str).str.contains("POLICY|MODE|EXPLOR", case=False, regex=True)
        ]
    else:
        timeline = pd.DataFrame()
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "# Fight trace\n\n"
        "The table contains the recorded fight timeline summary. Columns include policy, "
        "style/mode counts, guard blocks, exploration rate, reward-related damage, and outcome.\n\n"
        "```text\n"
        + frame.to_string(index=False)
        + "\n```\n\n## Decision timeline\n\n"
        + (timeline.to_string(index=False) if not timeline.empty else "No policy events recorded.")
        + "\n",
        encoding="utf-8",
    )
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
