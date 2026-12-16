from __future__ import annotations

import sys

from countershift.__main__ import build_parser


def test_main_play_defaults_to_adaptive_policy():
    args = build_parser().parse_args(["play"])
    assert args.policy == "rule_based"
    assert not args.no_record


def test_run_game_demo_is_opt_in(monkeypatch):
    import countershift.__main__ as cli
    import scripts.run_game as launcher

    seen = {}

    def capture(args):
        seen.update(vars(args))
        return 0

    monkeypatch.setattr(cli, "_cmd_play", capture)
    monkeypatch.setattr(sys, "argv", ["run_game.py", "--bot-demo", "-d", "hard"])
    assert launcher.main() == 0
    assert seen["policy"] == "debug"
    assert seen["difficulty"] == "hard"
