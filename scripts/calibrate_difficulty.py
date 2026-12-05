"""Work out the boss/player HP that actually produce the fight length you asked for.

    python scripts/calibrate_difficulty.py            # measure and print a table
    python scripts/calibrate_difficulty.py --write     # ...and write it into base.yaml

WHY THIS EXISTS
    Guessing HP is how we ended up with a 67-second fight that was meant to be 45, and
    a "hard" preset that lasted 7.6 seconds. Fight LENGTH is the design target; HP is the
    consequence. So measure damage per second, then set HP = dps * target_seconds.

HONEST LIMITATION
    The stand-in player below is a competent scripted player, not a human: it aims
    perfectly, attacks whenever legal and dodges on most telegraphs. It is a *lower*
    bound on how fast a good human wins and an *upper* bound on how badly they lose.
    Use its output as a starting point, then let the human playtest settle it.
"""

from __future__ import annotations

import argparse
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from countershift.core.config import load_config  # noqa: E402
from countershift.entities.intent import Intent  # noqa: E402
from countershift.play.fight import Fight  # noqa: E402
from countershift.utils.geometry import distance, normalize  # noqa: E402


def competent_player(cfg, seed: int, dodge_skill: float = 0.7):
    """A reasonable player: closes, attacks in range, backs off shields, dodges tells."""
    rng = random.Random(seed)
    fight = Fight(cfg, seed=seed)
    last_tel = 0.0
    while not fight.is_over and fight.clock.now < 300:
        snap = fight.snapshot()
        boss, player = snap.boss, snap.player
        dist = distance(player.pos, boss.pos)
        to = normalize((boss.pos[0] - player.pos[0], boss.pos[1] - player.pos[1]))

        dodge = False
        if boss.telegraph_active and boss.telegraph_remaining > last_tel:
            last_tel = boss.telegraph_remaining
            dodge = rng.random() < dodge_skill
        if not boss.telegraph_active:
            last_tel = 0.0

        blocked = boss.mode.value == "shield" and not boss.is_vulnerable
        move = (0.0, 0.0)
        if blocked and dist < 110:
            move = (-to[0], -to[1])          # step out of counter range
        elif dist > 60:
            move = to                        # close the gap
        reach = fight.player.stats.attack_range + fight.boss.stats.radius
        attack = dist <= reach and not blocked

        fight.step(Intent(move=move, aim=to, attack_pressed=attack, dodge_pressed=dodge))

    return fight.result()


def measure(cfg, seeds=range(1, 7)):
    results = [competent_player(cfg, s) for s in seeds]
    wins = sum(1 for r in results if r.outcome.value == "player_win")
    avg_dur = sum(r.duration for r in results) / len(results)
    avg_boss_dmg = sum(r.damage_taken for r in results) / len(results)   # player->boss
    avg_taken = sum(r.damage_dealt for r in results) / len(results)      # boss->player
    dps = avg_boss_dmg / max(avg_dur, 0.01)
    return wins, avg_dur, dps, avg_taken / max(avg_dur, 0.01)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="write results into configs/base.yaml")
    args = ap.parse_args()

    base = load_config("base")
    presets = base.section("difficulty")["presets"]

    print("\nCalibrating. Stand-in player: perfect aim, attacks in range, dodges 70%.\n")
    print(f"{'preset':8s} {'target':>7s} {'boss dps':>9s} {'boss->you dps':>14s} "
          f"{'suggested boss HP':>18s} {'suggested your HP':>18s}")
    out: dict[str, dict[str, int]] = {}
    for name, pre in presets.items():
        # measure against a big boss so the sample is not cut short by a quick kill
        probe = base.with_overrides({"boss.max_hp": 4000, "player.max_hp": 4000})
        _w, dur, boss_dps, taken_dps = measure(probe)
        target = pre["target_seconds"]
        boss_hp = int(round(boss_dps * target / 10) * 10)
        # you should survive roughly the whole fight if you play well, and die if you
        # don't: 1.6x the incoming damage over the target duration
        player_hp = int(round(taken_dps * target * 1.6 / 10) * 10)
        out[name] = {"boss_hp": boss_hp, "player_hp": player_hp}
        print(f"{name:8s} {target:6.0f}s {boss_dps:8.1f} {taken_dps:13.1f} "
              f"{boss_hp:17d} {player_hp:17d}")

    # verify the suggestions actually land near the target
    print("\nverifying:\n")
    print(f"{'preset':8s} {'target':>7s} {'actual':>8s} {'wins':>7s}  {'note'}")
    ok = True
    for name, hp in out.items():
        cfg = base.with_overrides({"boss.max_hp": hp["boss_hp"],
                                   "player.max_hp": hp["player_hp"]})
        wins, dur, _, _ = measure(cfg)
        target = presets[name]["target_seconds"]
        delta = (dur - target) / target
        note = "good" if abs(delta) <= 0.30 and wins >= 2 else "needs work"
        if note != "good":
            ok = False
        print(f"{name:8s} {target:6.0f}s {dur:7.1f}s {wins:3d}/6  {note} ({delta:+.0%})")

    if args.write:
        path = Path(__file__).resolve().parents[1] / "configs" / "base.yaml"
        text = path.read_text(encoding="utf-8")
        for name, hp in out.items():
            block = re.search(
                rf"(\n    {name}:\n      target_seconds: \d+\n)"
                rf"      boss_hp: \d+\n      player_hp: \d+\n", text)
            if block:
                text = text.replace(block.group(0),
                                    f"{block.group(1)}      boss_hp: {hp['boss_hp']}\n"
                                    f"      player_hp: {hp['player_hp']}\n")
        path.write_text(text, encoding="utf-8")
        print(f"\nwrote calibrated HP into {path}")
    print()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
