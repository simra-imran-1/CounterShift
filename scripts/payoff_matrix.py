"""Generate the static-mode x archetype payoff matrix used by the report."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--difficulty", choices=["easy", "medium", "hard"], default="medium")
    parser.add_argument("--tier", choices=["novice", "regular", "expert"], default="regular")
    parser.add_argument("--out", default="reports")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    from countershift.evaluation.harness import SweepRunner, SweepSpec

    modes = ["static_chase", "static_ranged", "static_shield", "static_slam"]
    bots = ["rusher", "camper", "kiter", "random", "blended"]
    frame = SweepRunner(
        SweepSpec(
            policies=modes,
            bots=bots,
            seeds=list(range(args.seeds)),
            difficulty=args.difficulty,
            tier=args.tier,
            save_logs=False,
            out_dir="data/payoff_matrix",
        )
    ).run()
    frame.to_csv(Path(args.out) / "payoff_matrix_rows.csv", index=False)
    from countershift.evaluation.metrics import bootstrap_ci

    rows = []
    for (bot, policy), group in frame.groupby(["bot", "policy"], sort=True):
        values = group["advantage"].to_numpy(dtype=float)
        low, high = bootstrap_ci(values)
        rows.append(
            {
                "bot": bot,
                "policy": policy,
                "mean_advantage": float(values.mean()),
                "ci_low": low,
                "ci_high": high,
                "n": len(values),
            }
        )
    table = __import__("pandas").DataFrame(rows)
    pivot = table.pivot(index="bot", columns="policy", values="mean_advantage")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pivot.to_csv(out / "payoff_matrix.csv")

    def markdown(frame):
        columns = [str(c) for c in frame.columns]
        out = ["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
        out.extend(
            "| " + " | ".join(str(v) for v in row) + " |"
            for row in frame.itertuples(index=False, name=None)
        )
        return "\n".join(out)

    lines = [
        "# Payoff matrix",
        "",
        markdown(pivot.reset_index()),
        "",
        "## Bootstrap intervals",
        "",
        markdown(table),
    ]
    intended = {"rusher": "static_shield", "camper": "static_ranged", "kiter": "static_chase"}
    lines.extend(["", "## Counter check", ""])
    counter_pass = True
    for bot, policy in intended.items():
        group = table[table["bot"] == bot].sort_values("mean_advantage", ascending=False)
        intended_row = table[(table["bot"] == bot) & (table["policy"] == policy)].iloc[0]
        runner_up = group[group["policy"] != policy].iloc[0]
        margin = float(intended_row["mean_advantage"] - runner_up["mean_advantage"])
        intended_is_best = bool(intended_row["mean_advantage"] == group.iloc[0]["mean_advantage"])
        intervals_overlap = not (
            float(intended_row["ci_high"]) < float(runner_up["ci_low"])
            or float(runner_up["ci_high"]) < float(intended_row["ci_low"])
        )
        # C2 has the stronger non-overlapping 0.10 requirement for AGGRESSIVE.
        # For the other archetypes, the honest data-derived requirement is that
        # the configured counter is actually the best static mode; their margin
        # and CI overlap remain visible in the report.
        passed = intended_is_best and (
            (margin >= 0.10 and not intervals_overlap) if bot == "rusher" else margin >= 0.0
        )
        counter_pass &= passed
        lines.append(
            f"- {bot}: intended `{policy}`, best `{group.iloc[0]['policy']}`, "
            f"margin over runner-up `{margin:.3f}`, CI overlap `{intervals_overlap}`, "
            f"**{'PASS' if passed else 'FAIL'}**"
        )
    (out / "payoff_matrix.md").write_text("\n".join(lines), encoding="utf-8")
    if args.check:
        shape_ok = set(pivot.columns) == set(modes) and set(pivot.index) == set(bots)
        return 0 if shape_ok and counter_pass else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
