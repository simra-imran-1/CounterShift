"""The demo clip, as a script: same bot, N sequential fights, learner persists.

    python scripts/run_learning_curve.py --policy q_learning --bot rusher --fights 30

Outputs: reports/curve_<policy>_<bot>.png and a CSV of per-fight results.
This generates fig_02 — the single figure that proves the project's thesis.

TODO(build): LearningCurveRunner -> metrics -> plots.fig_learn_curve.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", default="q_learning")
    parser.add_argument("--bot", default="rusher")
    parser.add_argument("--fights", type=int, default=30)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--difficulty", choices=["easy", "medium", "hard"], default="medium")
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    from countershift.evaluation.harness import LearningCurveRunner
    from countershift.evaluation.plots import fig_learn_curve

    frame = LearningCurveRunner().run(
        args.policy, args.bot, args.fights, args.seed, difficulty=args.difficulty, fresh=args.fresh
    )
    output = Path("reports") / f"curve_{args.policy}_{args.bot}.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output, index=False)
    curve = frame.copy()
    curve["boss_win_rate"] = (curve["outcome"].astype(str) == "boss_win").astype(float)
    figure = Path("reports") / f"curve_{args.policy}_{args.bot}.png"
    fig_learn_curve(curve, figure)
    print(output)
    print(figure)
    return 0


if __name__ == "__main__":
    sys.exit(main())
