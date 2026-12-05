"""Capture real frames to PNG — for the report, the README, and the team chat.

    SDL_VIDEODRIVER=dummy python scripts/capture_frames.py --out docs/screens

Runs the actual app with SDL's dummy driver, so there is no window and it works over SSH
or on a CI box. The images are genuine renderer output, not mockups.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/screens")
    ap.add_argument("--config", default="base")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--difficulty", default="medium",
                    choices=["easy", "medium", "hard"])
    args = ap.parse_args()

    import pygame

    from countershift.core.config import load_config
    from countershift.core.types import BossMode
    from countershift.render.app import App

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = load_config(args.config)
    # use the medium preset so screenshots show representative HP numbers
    pre = cfg.section("difficulty")["presets"][args.difficulty]
    cfg = cfg.with_overrides({"boss.max_hp": pre["boss_hp"],
                              "player_hp": pre["player_hp"],
                              "player.max_hp": pre["player_hp"]})
    app = App(cfg, debug_policy=True, seed=args.seed)

    def tick(n: int) -> None:
        for _ in range(n):
            app.fight.step(app.keyboard.poll(1 / 60, app.fight.snapshot()))
            app.fx.update(app.fight.clock.now)

    def enter(mode: BossMode) -> None:
        for _ in range(600):
            if app.fight.boss.can_switch() and (mode != BossMode.SLAM
                                                or app.fight.boss.slam_cd <= 0):
                break
            tick(1)
        app.fight.request_mode(mode, "capture")

    def shot(name: str) -> None:
        app._render()
        path = out / f"{name}.png"
        pygame.image.save(app.logical, str(path))
        print(f"  {path}  ({app.fight.boss.mode.value}, "
              f"telegraph {app.fight.boss.telegraph_frac * 100:.0f}%)")

    tick(90)
    enter(BossMode.CHASE); tick(40); shot("chase")
    enter(BossMode.SLAM); tick(8); shot("slam_early")
    tick(20); shot("slam")
    enter(BossMode.SHIELD); tick(40); shot("shield")
    enter(BossMode.RANGED); tick(45); shot("ranged")

    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
