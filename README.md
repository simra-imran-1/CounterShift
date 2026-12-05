# CounterShift

**An adaptive boss fight that learns to counter how *you* play.**

A 2D top-down arena boss fight in Python/Pygame. The boss watches your behaviour over a
sliding window, classifies your fighting style in real time, and picks the counter-strategy
that best punishes it — first with a hand-written counter table, then by *learning* which
mode actually works against your style. Both the detected style and the boss's current mode
are on screen, so the adaptation is visible rather than implied.

> **CS-272 Artificial Intelligence** · Department of Computing · Dr. Mehwish Awan
> Simra Imran (546831) · Muhammad Hamza Hashim (571509) · Muhammad Shehryar Azhar (570992)

**Status: `v0.2.0` — the fight is playable.** `core`, `entities`, `combat` and `render` are
implemented and tested (67 tests). The AI half — telemetry, the style classifier, and the
adaptation policies — is still scaffolded, so the HUD honestly reports "observing…".
**M2 (playable fight) is complete** — see [`docs/M2_playtest_log.md`](docs/M2_playtest_log.md)
for what five rounds of human playtesting found. Next up is M3 (telemetry).
See [`docs/08_roadmap.md`](docs/08_roadmap.md) for what lands after that.

Installing to *play* is small — `pip install -e ".[play]"` pulls pygame and PyYAML, nothing
else. The ML stack (numpy, pandas, scikit-learn, matplotlib) is the `ml` extra and is only
needed from M3 onward.

```bash
pip install -e ".[play]"
python scripts/run_game.py              # fight it: WASD, mouse aim, click, space to dodge
python scripts/run_game.py --bot-demo   # boss cycles its four modes so you can see them
python scripts/play_headless.py         # same fight, in the terminal, no window
```

![CounterShift gameplay](docs/screens/chase.png)

*Mid-fight: the HUD lives in framed bands instead of floating over the arena, the mode
chip and its plain-language hint are always visible, and the big callout tells you the one
thing that matters right now — swing, back off, or get out of the ring. More frames in
[`docs/screens/`](docs/screens/).*

## Difficulty

Fight **length** is the design target; HP is derived from it and then measured, not guessed.

```bash
python scripts/run_game.py -d easy      # ~30s
python scripts/run_game.py -d medium    # ~45s (default)
python scripts/run_game.py -d hard      # ~75s
python scripts/calibrate_difficulty.py  # re-derive HP if damage numbers change
```

---

## The idea in one diagram

```
   your play                    what the boss sees              what the boss does
┌──────────────┐   6 s window   ┌───────────────────┐  1 s    ┌──────────────────┐
│ close distance│ ────────────► │ avg_distance      │ ──────► │ AGGRESSIVE       │
│ attack often  │               │ attack_rate       │         │   → SHIELD       │
│ dodge rarely  │               │ dodge_rate        │         │ (rush into this  │
└──────────────┘               │ idle_ratio …      │         │  and get countered)│
                               └───────────────────┘         └──────────────────┘
                                         │
                                         ▼
                              classifier → style → policy → mode
                              (rules / k-means / Naive Bayes)
                              (rule table / bandit / Q-learning)
```

## Controls

| Action | Binding |
|---|---|
| Move | `WASD` |
| Aim | mouse |
| Attack | left click |
| Dodge (0.18 s invulnerable, 1.2 s cooldown) | `Space` |
| Pause · Restart · Quit | `P` · `R` · `Esc` |
| Debug panel · toggle mode-cycle · force mode | `F1` · `F2` · `1`–`4` |

## Boss modes and what beats them

| Mode | The threat | Beaten by |
|---|---|---|
| **CHASE** | melee arc after a 0.45 s wind-up, long recovery | bait the swipe, punish the recovery |
| **RANGED** | telegraphed 3-shot volley, keeps ~320 px | pressure through the wind-up |
| **SHIELD** | 75% damage reduction + riposte | stop attacking; punish the 0.55 s vulnerable drop |
| **SLAM** | 165 px ring after a 0.85 s telegraph | step out, then step in during recovery |

Every damaging attack telegraphs for at least 300 ms. Losing must feel like a mistake.

## Repository map

```
countershift/
  core/         config · clock · rng · events · arena · shared types
  entities/     player · boss · projectiles · input intents
  combat/       the four boss-mode FSMs · hit resolution · spawn
  telemetry/    sliding-window sampling · feature extraction · fight logs
  modeling/     style classifier (rules / k-means / Naive Bayes / RF) · corpus · eval
  policy/       rule table · bandit · Q-learning · fairness guards
  play/         fight orchestrator · sessions · scripted bots · replay
  render/       pygame ONLY here: theme · arena view · HUD · FX · app
  evaluation/   headless sweeps · metrics · report figures
  persistence/  versioned artifact store
configs/        base.yaml + one file per experiment
docs/           design, AI loop, visuals/feel, evaluation plan, architecture, roadmap
tests/          one file per invariant — the docs' "never"s are tests
scripts/        run_game · run_eval · make_corpus · train_classifier · learning curve
```

## Documentation

| Doc | Read it for | Audience |
|---|---|---|
| [`docs/02_game_design_spec.md`](docs/02_game_design_spec.md) | modes, counters, player kit, fight structure, **open decisions** | all — **start here** |
| [`docs/03_ai_core_loop.md`](docs/03_ai_core_loop.md) | observation → modeling → adaptation → feedback → guards | Hamza, Shehryar |
| [`docs/04_ai_and_evaluation_plan.md`](docs/04_ai_and_evaluation_plan.md) | experiment matrix, metrics, statistics, threats to validity | Simra + report |
| [`docs/05_visuals_and_feel.md`](docs/05_visuals_and_feel.md) | palette, silhouettes, telegraph contract, feel budget | whoever does render |
| [`docs/06_architecture.md`](docs/06_architecture.md) | layering rules, data flow, determinism, testing | all |
| [`docs/07_data_and_logging.md`](docs/07_data_and_logging.md) | every on-disk schema | analysis code |
| [`docs/08_roadmap.md`](docs/08_roadmap.md) | milestones, 3-person split, cut list, risks | all |
| [`docs/10_kickoff_agenda.md`](docs/10_kickoff_agenda.md) | the 75-minute kickoff: 5 decisions, owners, dates | all — **run this first** |
| [`docs/decisions.md`](docs/decisions.md) | every decision with its reasoning and owner | all — append, never delete |
| [`docs/issues/`](docs/issues/README.md) | M1–M3 issue bodies ready to paste | whoever sets up the board |
| [`docs/09_project_proposal.md`](docs/09_project_proposal.md) | the original proposal + how the repo maps to it | submission |

## Design decisions worth knowing before you read code

1. **Simulation is pygame-free.** Only `render/` imports pygame; headless evaluation and
   tests need no display. A test enforces this.
2. **The AI touches the world in exactly one place:** `boss.set_mode()`. That single
   chokepoint is why "static vs adaptive" is an honest A/B and not two codebases.
3. **Fixed timestep, seeded RNG, recorded intents.** A fight is a pure function of
   `(config, seed, controller, policy)`. Replays must reproduce bit-identically.
4. **The classifier may say `UNKNOWN`.** The boss would rather chase a default than punish
   an imaginary style.
5. **Learning is warm-started from the rule table.** Fight one is already sensible, and any
   improvement over the rule baseline is attributable to learning alone.
6. **Guards are part of the design, not a patch.** Dwell limits, telegraph locks and
   exploration caps are what make adaptation *read* as adaptive instead of random.
7. **Research honesty is scoped in:** bots are not people, this is opponent-as-environment
   RL (not self-play), and 20 seeds is ±10 points on win rate. All of this is written down
   in `docs/04` §7 rather than discovered later.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

pip install -e ".[play]"                        # pygame + PyYAML only
python -m countershift play                    # fight it yourself
python scripts/play_headless.py                # watch a fight in the terminal
python -m countershift watch --bot rusher      # bot plays, AI panel visible
python -m countershift train --fights 400      # build corpus, fit classifier
python -m countershift eval --seeds 20         # 840-fight sweep + figures
python -m countershift curve --bot rusher      # the "it improves" clip
pytest -q                                      # invariants
./scripts/dev_check.sh                         # lint + types + tests + import smoke
```

## What success looks like (falsifiable, defined up front)

- **C1** — the rule-based adaptive boss beats the best static boss against ≥3 of 6 bots
  (paired, non-overlapping confidence intervals).
- **C2** — at least one learning policy beats the rule baseline against ≥2 of 6 bots, and
  its learned preference differs from the hand-written table (it actually *learned*).
- **C3** — the style classifier exceeds macro-F1 0.75 on held-out blended players and holds
  ≥0.60 under moderate noise.

Failure of these is a reportable result, not a project failure. See `docs/04` §8.

## Scope (committed, not a draft)

In: one arena, one boss, four modes, one human player, six bots, three classifier tiers,
three adaptation tiers, headless evaluation, nine figures.
Out: extra bosses/arenas, art assets, deep RL, audio beyond placeholder cues, menus,
networking, save games.

## License

MIT — see [`LICENSE`](LICENSE).
