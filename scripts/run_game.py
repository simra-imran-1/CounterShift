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

from countershift.core.config import load_config  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="base")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--bot-demo", action="store_true",
                    help="cycle the four boss modes on a timer (no AI yet)")
    ap.add_argument("--easy", action="store_true", help="boss 450 HP, you 160 HP")
    ap.add_argument("--hard", action="store_true", help="boss 900 HP, you 100 HP")
    ap.add_argument("--boss-hp", type=float, default=None, help="override boss HP")
    ap.add_argument("--player-hp", type=float, default=None, help="override player HP")
    args = ap.parse_args()

    try:
        import pygame  # noqa: F401
    except ImportError:
        print('pygame is not installed. Run:  pip install -e ".[play]"', file=sys.stderr)
        return 1

    from countershift.render.app import App

    cfg = load_config(args.config)

    # Balance is a feel question, and feel questions are answered by playing, not by
    # a scripted bot. These switches exist so one session can settle the numbers.
    overrides = {}
    if args.easy:
        overrides.update({"boss.max_hp": 450, "player.max_hp": 160})
    if args.hard:
        overrides.update({"boss.max_hp": 900, "player.max_hp": 100})
    if args.boss_hp is not None:
        overrides["boss.max_hp"] = args.boss_hp
    if args.player_hp is not None:
        overrides["player.max_hp"] = args.player_hp
    if overrides:
        cfg = cfg.with_overrides(overrides)
        print("balance override: " + ", ".join(f"{k}={v:g}" for k, v in overrides.items()))

    app = App(cfg, debug_policy=args.bot_demo, seed=args.seed)
    result = app.run()

    if result is not None:
        print(f"\n  {result.outcome.value} after {result.duration:.1f}s "
              f"| you dealt {result.damage_taken:.0f} | you took {result.damage_dealt:.0f}")
        print(f"  modes: " + ", ".join(f"{k} {v:.1f}s" for k, v in
                                       sorted(result.mode_counts.items())) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
