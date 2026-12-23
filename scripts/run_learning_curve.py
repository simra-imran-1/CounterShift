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
    parser.add_argument("--state-path", default=None)
    args = parser.parse_args()
    from countershift.evaluation.harness import LearningCurveRunner

    frame = LearningCurveRunner().run(
        args.policy, args.bot, args.fights, args.seed, difficulty=args.difficulty, fresh=args.fresh,
        state_path=args.state_path
    )
    output = Path("results") / f"curve_{args.policy}_{args.bot}.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output, index=False)
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
