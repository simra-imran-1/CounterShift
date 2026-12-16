"""Play a fight in the terminal — no window, no pygame, just the numbers.

WHY: before the render layer exists, this is how we check that the fight is balanced and
that the boss's brain is doing something. It prints one line per second: where the player
is, what mode the boss is in, and who is bleeding.

    python scripts/play_headless.py                 # a simple scripted player
    python scripts/play_headless.py --idle          # stand still and die
    python scripts/play_headless.py --seed 4 --verbose

Once `render/app.py` lands this is still useful for eyeballing balance quickly.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from countershift.core.config import load_config
from countershift.core.events import EventBus
from countershift.entities.intent import Intent
from countershift.play.ai_controller import AIController
from countershift.play.fight import Fight
from countershift.play.observation import Observation
from countershift.policy.guard import GuardConfig, PolicyFactory, PolicyGuard
from countershift.utils.geometry import normalize

BAR = "█"
EMPTY = "░"


def bar(value: float, maximum: float, width: int = 18) -> str:
    frac = 0.0 if maximum <= 0 else max(0.0, min(1.0, value / maximum))
    filled = round(frac * width)
    return BAR * filled + EMPTY * (width - filled)


def scripted_intent(fight: Fight, idle: bool) -> Intent:
    """A decent-but-not-great player: close the gap, swing in range, dodge late."""
    if idle:
        return Intent()
    p, b = fight.player.pos, fight.boss.pos
    to_boss = normalize((b[0] - p[0], b[1] - p[1]))
    dist = ((b[0] - p[0]) ** 2 + (b[1] - p[1]) ** 2) ** 0.5
    backing_off = fight.boss.mode.value in {"slam", "shield"}
    move = (-to_boss[0], -to_boss[1]) if (backing_off and dist < 190) else to_boss
    return Intent(
        move=move,
        aim=to_boss,
        attack_pressed=dist < fight.player.stats.attack_range * 0.9 and not backing_off,
        dodge_pressed=fight.boss.telegraph_active and fight.boss.telegraph_frac > 0.75,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="base")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--idle", action="store_true", help="stand still and take it")
    ap.add_argument("--policy", default="rule_based")
    ap.add_argument("--verbose", action="store_true", help="print every tick of a decision")
    ap.add_argument("--seconds", type=float, default=90.0)
    ap.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=None)
    args = ap.parse_args()

    cfg = load_config(args.config).with_difficulty(args.difficulty)
    fight = Fight(cfg, seed=args.seed, bus=EventBus(), policy=args.policy, max_seconds=args.seconds)
    observation = Observation(cfg, bus=fight.bus)
    observation.attach(fight)
    policy = PolicyFactory.build(args.policy, cfg, seed=args.seed)
    controller = AIController(
        fight,
        policy,
        PolicyGuard(GuardConfig.from_config(cfg)),
        observation,
        cfg,
    )
    fight.attach_ai(controller)

    print(
        f"\n  {cfg.get('boss.name')}   seed={args.seed}   "
        f"policy={'idle dummy' if args.idle else 'scripted player'}"
    )
    print("  " + "─" * 74)
    print(f"  {'t':>5}  {'boss hp':<22}{'you':<22}{'mode':<11}{'style':<14}{'dist':>6}")

    last_second = -1
    while not fight.is_over and fight.clock.now < args.seconds:
        fight.step(scripted_intent(fight, args.idle))
        t = fight.clock.now
        if int(t) != last_second:
            last_second = int(t)
            snap = fight.snapshot()
            dist = (
                (snap.boss.pos[0] - snap.player.pos[0]) ** 2
                + (snap.boss.pos[1] - snap.player.pos[1]) ** 2
            ) ** 0.5
            print(
                f"  {t:5.1f}  {bar(snap.boss.hp, snap.boss.max_hp):<22}"
                f"{bar(snap.player.hp, snap.player.max_hp):<22}"
                f"{snap.boss.mode.value:<11}{observation.style.value:<14}{dist:6.0f}"
            )

    result = fight.result()
    print("  " + "─" * 74)
    print(f"  OUTCOME   {result.outcome.value}   after {result.duration:.1f}s")
    print(f"  damage    you dealt {result.damage_taken:.0f}   boss dealt {result.damage_dealt:.0f}")
    print(
        "  modes     " + "  ".join(f"{k} {v:.0f}s" for k, v in sorted(result.mode_counts.items()))
    )
    print(f"  switches  {result.switches}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
