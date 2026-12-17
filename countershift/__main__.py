"""Command-line entry point for CounterShift."""

import argparse


def _cmd_play(args) -> int:
    """Shared launcher used by both ``python -m`` and scripts/run_game.py."""
    from countershift.core.config import load_config
    from countershift.render.app import App

    cfg = load_config(args.config)
    cfg = cfg.with_difficulty(args.difficulty)
    overrides = {}
    if args.boss_hp is not None:
        overrides["boss.max_hp"] = args.boss_hp
    if args.player_hp is not None:
        overrides["player.max_hp"] = args.player_hp
    if overrides:
        cfg = cfg.with_overrides(overrides)
    policy = "rule_based" if args.policy == "debug" else args.policy
    return 0 if App(
        cfg,
        seed=args.seed,
        policy=policy,
        debug_policy=args.policy == "debug",
        record=False if args.no_record else bool(args.record),
        fresh=args.fresh,
    ).run() is not None else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="countershift")
    sub = parser.add_subparsers(dest="command")
    play = sub.add_parser("play", help="start the pygame fight")
    play.add_argument("--config", default="base")
    play.add_argument("--seed", type=int, default=0)
    play.add_argument("--difficulty", choices=("easy", "medium", "hard"), default="medium")
    play.add_argument("--boss-hp", type=float, default=None)
    play.add_argument("--player-hp", type=float, default=None)
    play.add_argument("--policy", choices=("rule_based", "q_learning", "static_chase", "static_ranged", "static_shield", "static_slam", "debug"), default="rule_based")
    play.add_argument("--record", action="store_true")
    play.add_argument("--no-record", action="store_true")
    play.add_argument("--fresh", action="store_true")
    evaluation = sub.add_parser("eval", help="run headless evaluation")
    evaluation.add_argument("--seeds", type=int, default=25)
    args = parser.parse_args(argv)
    if args.command == "play":
        from countershift.core.config import load_config
        from countershift.render.app import App
        return _cmd_play(args)
    if args.command == "eval":
        from scripts.run_eval import main as run_eval
        return run_eval(["--seeds", str(args.seeds)])
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
