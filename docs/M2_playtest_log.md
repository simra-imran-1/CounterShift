# M2 playtest log

The M2 gate says: *a human has played it and the feedback is written down.* This is that
record. It is deliberately raw — what the player said, what it turned out to be, what changed.

---

## Session 1 — first playable build

**Setup:** fresh zip, `python scripts\run_game.py --easy`.

**Reported**

> "boss_win after 74.0s | damage dealt 0 | taken 100"

**What it actually was:** the player did zero damage for an entire fight.

**Cause:** the swing arc was 90° and there was no aim assist, so a mouse cursor more than
~40° off the boss meant *every* swing missed. Measured directly: 0 hits at 40°, 50°, 60° and
90° of aim error. From the player's side this is indistinguishable from a broken attack.

**Fix:** arc 90° → 120°, plus a 60° auto-face cone. After: full hit rate out to 40°, tapering
to zero at 60°.

**Also fixed in this session:** a committed render test that only passed in one ordering
(all four cases shared one `App`, so by the third the fight had already ended).

---

## Session 2

**Reported**

> "boss_win after 67.0s | you dealt 270 | you took 160" and "chase 66.1s"

**What it actually was:** the boss never left CHASE. It cycled through exactly one mode for
67 seconds.

**Cause:** `request_mode()` is the only door into a non-CHASE mode, and its only caller was
the debug mode-cycle, which required `--bot-demo`. The four-mode boss was a one-mode boss by
default.

**Fix:** mode cycling is the default. `--no-cycle` for CHASE only.

**Also:** the result summary said `boss_win`, which the player read as "I won" when it means
the boss won. Reworded to name the outcome plainly.

---

## Session 3 — the questions that steered the biggest changes

Asked: fight length, are the modes distinct, anything unfair, how do the visuals look.

**Reported**

> 1. "there are gonna be easy, medium and hard play so, if the fight length would be
>    according to that."
> 2. "hmm, its ok" (modes)
> 3. "nah but im not sure how to attack and switch modes"
> 4. "uh the window's visual itself arent that pleasing"

**3 — "not sure how to attack".** This is the most damning feedback of the whole milestone:
the core verb was not discoverable. Three fixes, none subtle:

- permanent controls legend in the HUD (`WASD move  MOUSE aim  CLICK attack  SPACE dodge`)
- one large callout for the single thing that matters now: `SWING`, `BLOCKED`,
  `HIT IT NOW`, `GET OUT`
- a plain-language hint per mode under the boss bar, which never contradicts the callout

**Also found by measuring while fixing it:** the dodge i-frame window is 0.18 s wide and
pressing earlier did *nothing at all*, with no feedback. Press 250 ms before impact → every
hit lands; press 200 ms before → every hit lands; press inside the window → zero hits. The
window is now drawn on the player.

**And a feel bug:** dodge cooldown 1.2 s against a boss swing every 0.94 s meant even perfect
dodging ate every second swing. Chase cadence slowed to 1.34 s per cycle (1.12 dodges
available per swing), chase damage 18 → 15. The dodge itself was not touched — D1 is a team
decision.

**4 — visuals.** Rebuilt rather than restyled: HUD moved into framed bands top and bottom,
arena becomes a lit stage in the middle (depth gradient, major/minor grid, border glow), a
six-step type scale instead of everything at 12–22 px.

**1 — difficulties.** Fight *length* is now the design target and HP is derived from it.
`scripts/calibrate_difficulty.py` measures damage-per-second, computes HP, then verifies the
result. First attempt at guessing produced a "hard" preset lasting 7.6 seconds; the calibrated
version lands within 3% on all three (30.2 s / 45.5 s / 74.8 s). Skill check: a simulated
first-timer wins 4/5 on easy and 2/5 on medium.

**2 — modes.** Left alone deliberately. A timer picks modes today, so "does it counter my
play?" cannot be asked yet. That question belongs to M6, not M2.

---

## Gate status

- [x] A human has played full fights — several, across five iterations
- [x] Feedback written down (this file)
- [x] Fight length is now controllable and calibrated rather than guessed
- [x] `core/types.py` frozen; changes since have been additive (`telegraph_fraction`)
- [ ] **A second person has played it.** Still open. One person's feedback found four
      serious bugs; a fresh pair of eyes would find more, and this is cheap to do.

The last box is the honest one. It is the only part of M2 not done, and it needs Hamza or
Shehryar rather than more code.
