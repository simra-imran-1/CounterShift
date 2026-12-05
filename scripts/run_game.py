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
    # Until the adaptation policy lands (M6), something has to choose boss modes, and the
    # honest default is "cycle them all" - otherwise 67-second fight is 66 seconds of
    # CHASE and the other three modes may as well not exist.
    ap.add_argument("--bot-demo", dest="bot_demo", action="store_true", default=True,
                    help="cycle the four boss modes on a timer (default until the policy lands)")
    ap.add_argument("--no-cycle", dest="bot_demo", action="store_false",
                    help="boss stays in CHASE forever (useful for learning one fight)")
    ap.add_argument("--difficulty", "-d", default=None,
                    choices=["easy", "medium", "hard"],
                    help="easy ~30s fight, medium ~45s, hard ~75s (default: medium)")
    # kept as short aliases so muscle memory and old notes still work
    ap.add_argument("--easy", action="store_true", help="alias for -d easy")
    ap.add_argument("--hard", action="store_true", help="alias for -d hard")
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
    want = args.difficulty or ("easy" if args.easy else "hard" if args.hard else
                               cfg.get("difficulty.default", "medium"))
    presets = cfg.section("difficulty").get("presets", {})
    if want in presets:
        preset = presets[want]
        overrides.update({"boss.max_hp": preset["boss_hp"],
                          "player.max_hp": preset["player_hp"]})
        label = f"difficulty: {want}  (aiming for ~{preset['target_seconds']}s fight)"
    if args.boss_hp is not None:
        overrides["boss.max_hp"] = args.boss_hp
    if args.player_hp is not None:
        overrides["player.max_hp"] = args.player_hp
    if overrides:
        cfg = cfg.with_overrides(overrides)
        print(label + "  ·  " + ", ".join(f"{k}={v:g}" for k, v in overrides.items())
              if want in presets else
              "balance override: " + ", ".join(f"{k}={v:g}" for k, v in overrides.items()))

    app = App(cfg, debug_policy=args.bot_demo, seed=args.seed)
    if not args.bot_demo:
        print("boss mode: CHASE only (--no-cycle). The adaptation policy lands at M6.")
    result = app.run()

    if result is not None:
        who = {"player_win": "YOU WON", "boss_win": "THE BOSS WON"}.get(
            result.outcome.value, result.outcome.value.upper())
        print(f"\n  {who}   in {result.duration:.1f}s")
        print(f"  you dealt {result.damage_taken:.0f} damage, took {result.damage_dealt:.0f}")
        print(f"  boss spent: " + ", ".join(
            f"{k} {v:.0f}s" for k, v in sorted(result.mode_counts.items(),
                                               key=lambda kv: -kv[1])))
        if args.bot_demo:
            print("  (modes cycled on a timer: the adaptation policy is not built yet)\n")
        else:
            print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
