"""Run the full evaluation sweep and regenerate every report figure.

    python scripts/run_eval.py                       # base sweep, 20 seeds
    python scripts/run_eval.py --seeds 5 --workers 4 # quick smoke sweep

Outputs: results/<run_id>/{index.csv,summary.csv} and three graphs in results/.
This script is the one that must finish in under a couple of minutes — it is run
often, and slowness here is what stops people from checking their own work.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--no-figures", action="store_true")
    parser.add_argument("--cap", type=float, choices=[90.0, 150.0], default=None)
    parser.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=None)
    parser.add_argument("--classifier", choices=["auto", "rule", "gnb"], default=None)
    parser.add_argument("--tier", choices=["novice", "regular", "expert"], default="regular")
    parser.add_argument("--train-fights", type=int, default=60)
    parser.add_argument("--q-table", default=None, help="trained Q-table to use when --train-fights is 0")
    args = parser.parse_args(argv)
    from countershift.core.config import Config
    from countershift.evaluation.harness import SweepRunner, SweepSpec
    from countershift.evaluation.metrics import summarize
    from countershift.evaluation.plots import build_all
    cfg = Config.load(args.config)
    difficulty = args.difficulty or cfg.get("difficulty.default", "medium")

    training = None
    if args.train_fights:
        from countershift.evaluation.harness import LearningCurveRunner

        training = LearningCurveRunner().run(
            "q_learning",
            ["rusher", "kiter", "camper"],
            fights=args.train_fights,
            seed=args.seeds + 100_000,
            config_path=args.config,
            difficulty=difficulty,
            fresh=True,
            state_path="results/q_table.json",
        )
        Path("results").mkdir(parents=True, exist_ok=True)
        training.to_csv("results/q_learning_training.csv", index=False)

    policies = cfg.get("evaluation.policies", None)
    bots = cfg.get("evaluation.bots", None)
    q_table_path = args.q_table
    if args.train_fights == 0 and not q_table_path:
        policies = [policy for policy in (policies or []) if policy != "q_learning"]
        print("Skipping q_learning: --train-fights 0 requires --q-table")
    spec = SweepSpec(
        policies=list(policies or []),
        bots=list(bots or []),
        seeds=list(range(args.seeds)),
        workers=args.workers,
        max_fight_seconds=float(
            args.cap
            if args.cap is not None
            else cfg.get("evaluation.max_fight_seconds_long", 150.0)
        ),
        save_logs=bool(cfg.get("evaluation.save_logs", True)),
        config_path=args.config,
        out_dir=str(cfg.get("evaluation.out_dir", "results")),
        difficulty=difficulty,
        tier=args.tier,
        classifier=args.classifier,
        q_table_path=q_table_path,
    )
    frame = SweepRunner(spec).run()
    print(summarize(frame).to_string(index=False))
    aborted = frame[frame.get("aborted", False).astype(bool)] if "aborted" in frame else frame.iloc[0:0]
    if not aborted.empty:
        print("Evaluation aborted rows:")
        print(aborted[[c for c in ("policy", "bot", "seed", "error") if c in aborted]])
        return 1
    if not args.no_figures:
        adaptation = SweepRunner(SweepSpec(
            policies=["rule_based", "q_learning"], bots=["shifter"], seeds=list(range(25)),
            workers=args.workers, max_fight_seconds=float(cfg.get("evaluation.max_fight_seconds_long", 150.0)),
            save_logs=bool(cfg.get("evaluation.save_logs", True)), config_path=args.config,
            out_dir=str(cfg.get("evaluation.out_dir", "results")), difficulty=difficulty,
            tier=args.tier, classifier=args.classifier, q_table_path=q_table_path,
        )).run()
        build_all(frame, Path(str(cfg.get("evaluation.figure_dir", "results"))), training, adaptation)
    return 0


if __name__ == "__main__":
    sys.exit(main())
