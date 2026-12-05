# M2 — Playable fight (the gate)

**Labels:** `milestone:M2` `area:sim` `area:render` `priority:high`
**Estimate:** 5–7 days · **Depends on:** M1 · **Blocks:** M3, M5, M6

> Paste as the issue body. Title: `M2 · Playable fight — player, boss, four modes, hit resolution, render`

---

## Goal

**A human can sit down and fight the boss**, with all four modes, real telegraphs, and a
readable screen. The boss is driven by a *static* policy at this stage — adaptation comes at
M6.

This is the project's gate. Pillar P5 and the roadmap both say it: if the fight is not
enjoyable with a scripted boss, no amount of learning saves it. Do not skip the playtest.

## What's in scope

| File | Deliverable |
|---|---|
| `entities/player.py` | move / attack (windup→active→recovery) / dodge with i-frames / cooldowns / `snapshot()` |
| `entities/boss.py` | body, `set_mode` with dwell rules, `apply_damage` (shield-aware), phase, `snapshot()` |
| `entities/projectile.py` | fixed pool, swept hit tests, wall despawn |
| `entities/intent.py` | `KeyboardSource`: WASD, mouse aim, LMB attack, Space dodge |
| `combat/boss_modes.py` | CHASE, RANGED, SHIELD, SLAM + REPOSITION, registry, `can_enter` |
| `combat/resolution.py` | melee arc, circle overlap, damage routing — **the only writer of `.hp`** |
| `combat/spawn.py` | `FightFactory.build` from config, seeded |
| `play/fight.py` | the 12-step tick pipeline; render steps become no-ops headless |
| `render/theme.py` | palette, mode colours, silhouette map, timing constants |
| `render/arena_view.py` | floor + grid, telegraphs, entities with per-mode silhouettes, projectiles |
| `render/hud.py` | boss/player bars, mode chip, timer (style chip stubbed until M5) |
| `render/fx.py` | telegraph pulse, hitstop flag, screen shake, impact burst, dodge trail, vulnerable glow |
| `render/app.py` | window, fixed-timestep accumulator, pause, F1, restart, quit |

## Out of scope

Adaptation, classifier, HUD style chip, bots, logging, evaluation. Boss mode switching at this
stage is driven either by a static policy or a debug key — not by AI.

## Acceptance criteria — mechanics

- [ ] Player moves with WASD, attacks with LMB, dodges with Space; diagonal movement is normalised
- [ ] Dodge grants i-frames for `dodge.iframes` and has a working 1.2 s cooldown (per D1)
- [ ] Attack respects `attack_cooldown`; spamming cannot exceed 1/cooldown attacks per second
- [ ] All four modes are reachable and each behaves as specified in the docstrings
- [ ] **Every damaging attack telegraphs ≥ `feel.telegraph_min_duration` (0.30 s)** — assert it in a test
- [ ] Telegraph geometry and damaging geometry come from the *same* value
- [ ] SLAM cannot damage before its wind-up completes; recovery is a real punish window
- [ ] SHIELD reduces incoming damage by `shield.damage_mult` and ripostes on a blocked hit
- [ ] RANGED maintains its band and its volley is dodgeable
- [ ] `hp` is mutated in exactly one file (`combat/resolution.py`)
- [ ] Boss honours `mode_min_dwell`; committed attacks always complete
- [ ] Fight ends on hp ≤ 0 (either side) or the 90 s timeout, and reports an `Outcome`

## Acceptance criteria — feel and readability

- [ ] 60 fps at 1080p windowed, sim under 0.5 ms/tick
- [ ] All four modes are distinguishable **in silhouette alone** (greyscale screenshot test)
- [ ] Hitstop fires on confirmed hits (~45 ms) and is disable-able
- [ ] Screen shake capped at 6 px and disable-able
- [ ] Vulnerable windows are visibly distinct — the player learns the punish without being told
- [ ] The HUD is legible from 3 m away at 1080p

## Acceptance criteria — the gate itself

- [ ] **At least two people outside the area owner have played a full fight**
- [ ] Written feedback captured in the issue: what felt good, what felt unfair, what was unreadable
- [ ] Fight length lands in 45–75 s with the scripted boss (tune boss HP only, per design spec §6)
- [ ] `core/types.py` contract frozen at the end of this milestone (additive changes only after)

## Notes for whoever picks this up

- Order matters inside the tick: cooldowns → dodge → movement → attack → last_action. Changing
  it produces one-frame hit bugs that are miserable to debug. It's documented in `fight.py`.
- Telegraphs are *the* mechanic. If a player dies without seeing it coming, the bug is in this
  milestone, not in the AI.
- Resist adding player verbs. Every extra verb widens the classifier's problem later.
- The pause menu's policy switcher is cheap to add now and extremely convincing in a live demo
  (flip adaptive on/off mid-fight) — but it needs M6, so leave a hook.

## Definition of done

A human has played it and the feedback is written down. That's the bar.
