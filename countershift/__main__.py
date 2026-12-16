"""Command-line entry point for CounterShift."""

import argparse


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="countershift")
    sub = parser.add_subparsers(dest="command")
    play = sub.add_parser("play", help="start the pygame fight")
    play.add_argument("--seed", type=int, default=0)
    play.add_argument("--policy", choices=("rule_based", "q_learning", "static_chase", "static_ranged", "static_shield", "static_slam"), default="rule_based")
    evaluation = sub.add_parser("eval", help="run headless evaluation")
    evaluation.add_argument("--fights", type=int, default=100)
    args = parser.parse_args(argv)
    if args.command == "play":
        from countershift.core.config import load_config
        from countershift.render.app import App
        App(load_config(), seed=args.seed, policy=args.policy).run()
        return 0
    if args.command == "eval":
        from scripts.run_eval import main as run_eval
        run_eval(["--seeds", str(args.fights)])
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
