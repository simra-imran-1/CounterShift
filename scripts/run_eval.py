"""Run the full evaluation sweep and regenerate every report figure.

    python scripts/run_eval.py                       # base sweep, 20 seeds
    python scripts/run_eval.py --seeds 5 --workers 4 # quick smoke sweep

Outputs: data/sweeps/<run_id>/{index.csv,summary.csv}, reports/figures/*.png

TODO(build): build a SweepSpec from config + args, run it, summarise, plot.
This script is the one that must finish in under a couple of minutes — it is run
often, and slowness here is what stops people from checking their own work.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--no-figures", action="store_true")
    parser.add_argument("--cap", type=float, choices=[90.0, 150.0], default=None)
    parser.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=None)
    parser.add_argument("--classifier", choices=["auto", "rule", "gnb"], default=None)
    parser.add_argument("--tier", choices=["novice", "regular", "expert"], default="regular")
    parser.add_argument("--train-fights", type=int, default=0)
    args = parser.parse_args()
    from countershift.core.config import Config
    from countershift.evaluation.harness import SweepRunner, SweepSpec
    from countershift.evaluation.metrics import summarize
    from countershift.evaluation.plots import build_all
    cfg = Config.load(args.config)
    difficulty = args.difficulty or cfg.get("difficulty.default", "medium")

    if args.train_fights:
        from countershift.evaluation.harness import LearningCurveRunner

        for learner in ("q_learning",):
            for bot in ("rusher", "kiter", "camper"):
                LearningCurveRunner().run(
                    learner,
                    bot,
                    fights=args.train_fights,
                    seed=args.seeds,
                    config_path=args.config,
                    difficulty=difficulty,
                    fresh=True,
                )

    policies = cfg.get("evaluation.policies", None)
    bots = cfg.get("evaluation.bots", None)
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
    )
    frame = SweepRunner(spec).run()
    print(summarize(frame).to_string(index=False))
    if not args.no_figures:
        build_all(frame, Path(str(cfg.get("evaluation.figure_dir", "results"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
