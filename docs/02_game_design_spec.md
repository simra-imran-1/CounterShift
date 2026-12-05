# CounterShift — Game Design Spec

**Status:** skeleton (v0.1) · **Owner:** to assign · **Last touched:** 2026-12-05
**Audience:** Hamza, Shehryar, Simra — this is the doc to argue with before writing code.

---

## 1. The one-sentence pitch

A 2D top-down arena fight where the boss watches how you play, labels your fighting
style in real time, and changes its strategy to punish that style — with the labelling
and the choice both visible on screen.

## 2. Design pillars (when in doubt, these decide)

| # | Pillar | What it forces |
|---|--------|----------------|
| P1 | **Legible adaptation** | If the player cannot *see* that the boss adapted, the feature does not count. Every AI decision has an on-screen reason. |
| P2 | **Readable threats** | Every damaging attack has a telegraph ≥ 300 ms. Losing must always feel like a mistake, never a surprise. |
| P3 | **Adaptive, not cheating** | The boss may only react to what a fair opponent could perceive, on a 1 s cadence, with dwell limits. No frame-perfect counters. |
| P4 | **Same body, different brain** | Static and adaptive bosses share 100% of the combat code. Only the policy object differs — so the comparison in the report is honest. |
| P5 | **Fast to demonstrate, deep to explain** | A 45-second clip must be compelling; the docs must survive a 10-minute technical Q&A. |

## 3. Core loop (moment to moment)

```
see telegraph ──► choose: close / retreat / dodge ──► attack during a punish window
      ▲                                                        │
      └──────────── boss adapts its next mode ◄────────────────┘
                     (1 s cadence, style-aware)
```

The intended skill expression is **reading telegraphs and choosing when to commit**.
Not aim, not reaction speed, not grinding. This matters because the AI's counterplay is
built on the *structure* of those choices (rush / camp / dart), not on reflexes.

## 4. The four boss modes

Full behavioural spec, counterplay, and implementation notes live in
`countershift/combat/boss_modes.py`. Design summary:

| Mode | Threat | Counters | Beaten by | Silhouette |
|------|--------|----------|-----------|------------|
| **CHASE** | melee arc after a 0.45 s wind-up, real 0.35 s recovery | standing and trading; berserkers | bait the swipe, punish recovery | forward-spiked circle |
| **RANGED** | 3-shot volley, 0.30 s telegraph, maintains ~320 px | campers and passive players | pressure the wind-up; never stand still | diamond + barrel |
| **SHIELD** | 75% damage reduction + riposte on blocked hits | rushers who attack on cooldown | stop attacking, wait out the 0.55 s vulnerable drop | heavy front arc |
| **SLAM** | 165 px radius, 0.85 s ring telegraph, 0.60 s recovery | hit-and-run retreat paths, cornered players | leave the ring, step in during recovery | flat-bottomed hexagon + ground ring |
| *REPOSITION* | none — neutral transition | (legibility device, not a threat) | free reposition for both | plain dim circle |

### Mode-to-style counter matrix (the design intent, before any learning)

```
                 player style
              AGGRESSIVE  DEFENSIVE  HIT&RUN  UNKNOWN
   CHASE          -1         +1         0        +1     (-1 = bad matchup for boss)
   RANGED         -1         +2        -1        +1
   SHIELD         +2         -1         0         0
   SLAM           -1          0        +2         0
```

These signs are the **hypothesis** the project tests. If the learned tables disagree
with them, that is a result, not a bug — write it up. It is the most interesting thing
that can happen to this project.

## 5. Player kit (deliberately small)

| Action | Binding | Numbers | Design note |
|--------|---------|---------|-------------|
| Move | WASD | 220 px/s | Instant direction, no momentum — crisp, and makes bot imitation trivial. |
| Attack | LMB / J | 12 hp, 0.35 s CD, 52 px, 90° arc | Short range forces engagement; the arc means positioning matters. |
| Dodge | Space | 620 px/s burst, 0.18 s i-frames, 1.20 s CD | The one "skill" button. Cooldown is long enough that panic-dodging is punished. |
| Aim | Mouse | — | Free aim keeps the player interacting with the arena, not just the boss. |

No health pickups, no combos, no dodge charges, no meter. Every extra verb makes the
classifier's problem harder and the demo longer without improving the story.

## 6. Fight structure

```
0.0 s   boss intro beat (1.1 s) — it "wakes up". Reads as intentional, gives the
        player a moment to orient. Warm-up telemetry starts here.
1.1 s   fight live. Boss opens in REPOSITION -> CHASE (safe default).
~3-4 s  window has enough samples; classifier reports a first style with confidence.
        Until then the policy must not act on a guess (UNKNOWN -> chase).
every   decision_interval (1.0 s): features -> style (smoothed) -> policy -> guard
1.0 s   -> boss.set_mode()
33/66%  boss HP brackets change (enrage tuning + Q-learning state dimension).
end     player or boss at 0 hp, or 90 s timeout (a draw, counted separately).
```

**Target fight length: 45–75 s.** Below 40 s the classifier never has enough signal;
above 90 s the demo drags. Tune boss HP, not damage, to hit this window — HP adjusts
pacing without making the fight feel randomly lethal.

## 7. Difficulty knobs (in the order we should turn them)

1. `boss.general.mode_min_dwell` — the single biggest "how adaptive does it feel" dial.
2. `telemetry.window_seconds` (6 s) — shorter = twitchy, longer = sluggish.
3. `boss.max_hp` — the pacing dial.
4. `modeling.smoothing.k/n` — how quickly the boss commits to a read.
5. Per-mode damage — turn these LAST, because damage changes feel more than challenge.

## 8. Bots as specifications

Each bot is a *written claim* about a play style, and a test target. If a bot cannot
produce the behaviour it claims, the corpus is wrong and every downstream number is
wrong. So each bot has an assertion in the test suite (e.g. the rusher must spend >70%
of the fight within 120 px of the boss).

`rusher` → aggressive · `kiter` → hit-and-run · `camper` → defensive ·
`random` → noise control · `blended` → blend of two · `noisy_human` → human-like.

## 9. Out of scope (v1) — and why

| Not building | Why |
|--------------|-----|
| Multiple bosses / arenas | The claim is about adaptation, not content volume. |
| Sprites / animation frames | Proposal says simple shapes; every hour on art is an hour not on the AI. |
| Player abilities beyond attack/dodge | Each new verb widens the classifier's feature space. |
| Networking, save games, menus | Nothing to do with the thesis. |
| Deep RL (DQN/PPO) | Tabular Q + bandit are appropriate at this scale and far more explainable — and "why not DQN" is a good slide, not a gap. |
| Audio (beyond 3-4 placeholder cues) | Nice-to-have; telegraph readability can carry the fight without it. |

## 10. Open questions for the team discussion

> These five are D1–D5 in [`decisions.md`](decisions.md), with options, costs and a
> recommendation each. Settle them in [`10_kickoff_agenda.md`](10_kickoff_agenda.md) Block 1.

1. **Dodge i-frames vs. dodge distance** — full invulnerability during the dash, or
   damage reduction? Full i-frames are more readable; reduction is easier to balance.
2. **Should the boss ever fully idle?** A short neutral REPOSITION beat makes adaptation
   readable, but a boss that pauses can feel passive. Current pick: 0.45 s max.
3. **Do we show the raw feature numbers in the demo HUD?** They are convincing to an
   evaluator and clutter for a player. Current pick: yes, dimmed, bottom-left.
4. **Should the classifier be allowed to say "I don't know"?** Current pick: yes
   (UNKNOWN), and the boss falls back to CHASE. Hallucinating a style is worse.
5. **Fairness rule for switching mid-telegraph** — currently forbidden. Does that make
   the boss too predictable once a player notices? Worth playtesting.
