"""Launch the playable build.

    python scripts/run_game.py                 # fight it yourself
    python scripts/run_game.py --bot-demo      # boss cycles modes so you can see them all
    python scripts/run_game.py --seed 5

Controls
    WASD            move
    mouse           aim
    left click      attack
    space           dodge (0.18 s of invulnerability, 1.2 s cooldown)
    P pause   R restart   Esc/Q quit
    F1 debug panel   F2 toggle debug mode-cycle   1-4 force a boss mode (debug only)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from countershift.core.config import load_config


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="base")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument(
        "--bot-demo",
        action="store_true",
        default=False,
        help="opt in to the timed debug mode cycle",
    )
    ap.add_argument(
        "--difficulty",
        "-d",
        default=None,
        choices=["easy", "medium", "hard"],
        help="easy ~30s fight, medium ~45s, hard ~75s (default: medium)",
    )
    # kept as short aliases so muscle memory and old notes still work
    ap.add_argument("--easy", action="store_true", help="alias for -d easy")
    ap.add_argument("--hard", action="store_true", help="alias for -d hard")
    ap.add_argument("--boss-hp", type=float, default=None, help="override boss HP")
    ap.add_argument("--player-hp", type=float, default=None, help="override player HP")
    ap.add_argument(
        "--policy",
        default="rule_based",
        choices=[
            "rule_based",
            "bandit_ucb",
            "q_learning",
            "static_chase",
            "static_ranged",
            "static_shield",
            "static_slam",
            "debug",
        ],
    )
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--no-record", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    args = ap.parse_args()

    want = args.difficulty or (
        "easy"
        if args.easy
        else "hard"
        if args.hard
        else load_config(args.config).get("difficulty.default", "medium")
    )
    args.difficulty = want
    from countershift.__main__ import _cmd_play

    args.policy = "debug" if args.bot_demo else args.policy
    args.record = bool(args.record)
    return _cmd_play(args)


if __name__ == "__main__":
    sys.exit(main())
