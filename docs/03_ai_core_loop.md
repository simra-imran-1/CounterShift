# CounterShift — AI Core Loop

**Status:** skeleton (v0.1) · This is the technical heart of the project.
**Read with:** `docs/02_game_design_spec.md` (what it should feel like) and
`docs/04_ai_and_evaluation_plan.md` (how we prove it works).

---

## 1. The loop on one page

```
                        ┌──────────────────────────────────────────────┐
                        │              FIGHT (fixed 1/60 s)            │
                        └──────────────────────────────────────────────┘
   every frame                     every sample (20 Hz)          every 1.0 s
┌────────────────┐            ┌──────────────────────────┐   ┌──────────────────────┐
│ player intent  │            │ BehaviorTracker.tick()   │   │ FeatureExtractor     │
│      ↓         │            │  distance, speed,        │   │      ↓               │
│ player.update  │            │  attacks, dodges,        │   │ FeatureVector        │
│      ↓         │  ────────► │  damage, telegraph flags │──►│      ↓               │
│ boss.update    │            │      ↓                   │   │ SmoothedStyleEstimator│
│      ↓         │            │ SlidingWindow (6 s ring) │   │      ↓ PlayerStyle    │
│ projectiles    │            └──────────────────────────┘   │ Policy.decide()       │
│      ↓         │                                           │      ↓ BossMode       │
│ hit resolution │                                           │ PolicyGuard.check()   │
│      ↓         │                                           │      ↓               │
│ outcome check  │ ◄───────────── boss.set_mode(mode) ───────│ accepted mode         │
│      ↓         │                                           │      ↓               │
│ snapshot → log │ ──────────── IntervalReport ─────────────►│ Policy.observe()      │
└────────────────┘              (reward)                     │  (learn)             │
                                                             └──────────────────────┘
```

**The one chokepoint:** the AI affects the world *only* through `boss.set_mode()`.
That is what makes the static-vs-adaptive comparison legitimate — same body, one
different brain.

**The one clock rule:** the AI never runs per frame. It runs on its own cadence
(20 Hz sampling, 1 Hz decisions) regardless of frame rate, so its behaviour is
identical at 30 fps, 60 fps, and headless.

---

## 2. Stage 1 — Observation

**Owner:** `telemetry/` · **Implemented in:** `behavior_tracker.py`, `window.py`

### What we measure and why

| Feature | Definition | What it separates | Trap |
|---|---|---|---|
| `avg_distance` | mean player↔boss distance over 6 s | campers (high) vs rushers (low) | H&R and rushers can share a mean |
| `attack_rate` | attacks / s | pressure | a bot spamming attacks at nothing inflates it |
| `dodge_rate` | dodges / s | caution | panic-dodging looks "defensive" |
| `idle_ratio` | share of time at <25 px/s | campers | cornered ≠ idle |
| `closing_speed` | mean d(dist)/dt | committing vs orbiting | noise on short windows |
| `range_volatility` | stdev(distance) | orbiters vs darting H&R | — |
| `attack_after_telegraph_rate` | attacks within 0.35 s of a telegraph | **punishing openings** | needs accurate telegraph timestamps |
| `dodge_on_telegraph_ratio` | tele response rate | discipline | — |
| `damage_taken_rate` | hp/s lost | recklessness | depends on boss mode → debias in corpus |
| `hit_and_run_index` | attacks followed by retreat within 0.8 s | **AGG vs H&R** | the feature that makes the hard pair separable |

### The window

- Ring buffer, **6 s at 20 Hz = 120 samples**, fixed capacity, no allocation churn.
- Event counters are incremented by the bus and snapshotted per sample, so rates are
  *exact*, not approximations from sampled frames.
- `min_samples_ready = 20` (~1 s). Before that: `UNKNOWN`. The policy is not allowed to
  act on a guess.
- The warm-up period (first ~3-4 s) is logged but *excluded from training rows*, so the
  corpus never teaches the classifier what a "just started fighting" player looks like.

### Why 6 seconds

Short enough to react to a change of tactic within a fight; long enough that a single
dodge or a single whiffed attack does not move the label. 4 s is twitchy, 10 s never
adapts inside a 60 s fight. **This number is the second-most important tuning knob in
the project** after `mode_min_dwell`, and it should be ablated in the report.

---

## 3. Stage 2 — Player modeling (classification)

**Owner:** `modeling/` · **Implemented in:** `style_classifier.py`, `dataset.py`

### Classes

`AGGRESSIVE` · `DEFENSIVE` · `HIT_AND_RUN` · `UNKNOWN`

`UNKNOWN` is a first-class output and a design decision: the boss would rather chase a
default than punish an imaginary style. It also gives the classifier a legitimate way
to be honest, which makes the confidence numbers trustworthy.

### The three tiers (also the report's comparison)

1. **Rule classifier** — hand-tuned thresholds. Ships first, explains itself, always works.
2. **k-means** — discovers structure; if k=5 fits clearly better, we report the styles we
   found instead of the three we assumed. This is a *result*, not a deviation.
3. **Gaussian NB / Random Forest** — supervised on the bot corpus, best accuracy.

### The trap that will kill this project if ignored

The bots are four clean archetypes. A classifier trained on them gets ~99% accuracy and
then fails instantly on a human, because humans blend. Mitigation, all required:

- **blend two archetypes** with weight α ∈ [0, 0.5] per fight,
- **jitter** reaction delay, aim noise, dodge discipline per fight,
- **cycle the boss policy** during corpus generation, so no style is only ever seen
  against CHASE,
- **validate on held-out *archetype mixes***, not just held-out fights,
- **split by fight, never by window** (windows from one fight are near-duplicates),
- report a **robustness curve** (accuracy vs. injected noise) — the honest answer to
  "will this work on a person?"

### Temporal smoothing (mandatory)

Raw labels flicker. `SmoothedStyleEstimator` reports a style only after it wins **3 of
the last 5** windows *and* mean confidence > 0.55, and exposes `hold_time`. The policy
refuses to act on a style younger than 0.8 s.

Without this the boss thrash-switches and the demo looks broken. It is 30 lines of code
and it is the difference between "adaptive" and "glitchy".

---

## 4. Stage 3 — Adaptation (the boss's brain)

**Owner:** `policy/` · Three interchangeable implementations behind one `Policy` interface.

### 4.1 Reward (defined once, in `policy/base.py`)

```
r =  w_hit · damage_dealt_to_player
   − w_taken · damage_taken_from_player
   − w_style_miss · (mode failed to pressure the detected style)
   − w_switch · (mode changed without cause)
   + w_win · [fight won]
```

Defaults `1.0, 1.0, 0.5, 0.2, 10.0`, clipped to ±20.

Why it is not just "damage differential": the boss could farm a camper for 90 s and never
win. The switch penalty keeps fights legible; the win bonus aligns learning with the
actual objective. **This trade-off belongs in the report** — it is a real design decision,
not an implementation detail.

### 4.2 Rule policy (baseline, ships first)

| Style | Mode | Rationale |
|---|---|---|
| AGGRESSIVE | SHIELD | rushing into a shield gets riposted |
| DEFENSIVE | RANGED | refuse to let them camp at range |
| HIT_AND_RUN | SLAM | punishes retreat paths and burst windows |
| UNKNOWN | CHASE | safe default that keeps pressure on |

Plus: cooldown-aware fallbacks (never freeze), and a health-bracket tweak (below 30% HP
prefer ranged/slam — desperate boss, distinct third act).

### 4.3 Bandit (middle rung)

One bandit per detected style; arms = available modes.
`UCB1: pick argmax_a Q(s,a) + c·√(ln N(s)/N(s,a))`, or ε-greedy.

**Cold start = rule table prior.** One phantom pull per arm valued at the rule table's
choice. Consequences: fight one is already sensible; any improvement over the rule
baseline is attributable to learning alone; and the demo is good from the first second.

Learns *across* fights from a persisted JSON table → this is what powers the "watch it
improve over 20 fights" clip.

### 4.4 Q-learning (headline technique)

```
state  s = (player_style, boss_hp_bracket)     3 × 3 = 9 states
action a = boss_mode                           4 actions (REPOSITION excluded)
Q(s,a) ← Q(s,a) + α [ r + γ·max_a' Q(s',a') − Q(s,a) ]
α = 0.25, γ = 0.90, ε: 0.30 → 0.05, decaying ×0.85 per fight
```

Why the HP bracket: what works at full HP differs from closing out a kill, and it makes
the boss visibly change behaviour in the last third — a cheap, effective demo beat.

**Say this in the report:** this is *opponent-as-environment* RL, not self-play. The
player is part of the environment from the boss's point of view, and its policy is not
being optimised. That framing is correct and defensible; pretending it is a two-agent
game is not.

### 4.5 Static policies (the control)

`static_chase`, `static_ranged`, `static_shield`, `static_slam` are real, first-class
policies that simply never change mode. They share every line of combat code with the
adaptive boss. This is Pillar P4 and it is why the evaluation is credible.

---

## 5. Stage 4 — Feedback (the learning update)

Each decision interval produces an `IntervalReport`:

```python
damage_dealt, damage_taken           # from the event bus, exact
player_style_guess, chosen_mode      # what we believed / did
switches, duration
```

`policy.observe(report)` is the **only** place learning happens. Keeping the update in a
single method means: (a) we can unit-test the update rule in isolation, (b) we can log
every update, (c) an ablation can disable learning with one flag, (d) a "learning is
broken" bug has exactly one place to live.

---

## 6. Stage 5 — Guards (why it feels adaptive, not random)

`policy/guard.py` sits between the decision and the body. Any of these failing makes the
boss look broken or unfair:

| Guard | Rule | Failure it prevents |
|---|---|---|
| Telegraph lock | no mode change cancels a live telegraph | boss "cheating" by cancelling tells |
| Dwell | a mode lives ≥ 0.9 s | thrash-switching when the label flickers |
| Style hold | no action on a style younger than 0.8 s | reacting to noise |
| Streak cap | ≤3 consecutive uses of the same damage mode | monotony / RNG-farming |
| Availability | cooldowns respected (e.g. slam 4 s) | uncastable decisions |
| Exploration cap | ≤25% exploratory decisions per fight | a demo fight of pure flailing |

Blocked decisions are **counted and logged**, and shown in the debug HUD. Do not silently
fall back to the rule table on a block — that hides the bug you are trying to find.

---

## 7. Determinism and why it matters

Every fight is a pure function of `(config, seed, player_controller, policy)`.

- All randomness flows through `core.rng.Rng` with per-subsystem streams.
- The sim runs on a fixed timestep; real-time mode uses an accumulator with catch-up.
- Replays record *intents*, not world states, so a divergence proves a sim bug.

Without this, "the adaptive boss sometimes does something weird" is unfalsifiable. With
it, you can reproduce the weird thing on frame 1,842 and fix it.

---

## 8. Failure modes we expect (and the planned answer)

| Failure | Symptom | Answer |
|---|---|---|
| Classifier memorises bots | 99% offline, useless live | blended + jittered corpus, robustness curve |
| Label flicker | boss thrash-switches | smoothing k-of-n + dwell guard (already designed in) |
| Reward hacking | boss kites forever, never wins | win bonus + switch penalty + duration metric in eval |
| Bandit/Q too slow | no visible improvement in 20 fights | rule-table prior + α=0.25 + high decision rate |
| Learning only fits one bot | great vs rusher, terrible vs human | train on archetype mixture, validate on unseen mixes |
| Everything is balanced but boring | high win rate, low mode entropy | report mode entropy; target the middle |
| Fight too long/short | outside 45-75 s | tune boss HP only |

---

## 9. Implementation order (this loop, bottom-up)

1. `core` (config/clock/rng/events/arena) + `utils/geometry` + tests.
2. `entities` player + boss body with a *static* mode.
3. `combat` four modes + hit resolution — verify by hand in a window.
4. `render` arena + HUD (minimal) — now it is playable. **Get a human to play it.**
5. `telemetry` window + features — log a fight, eyeball the numbers, sanity-check.
6. `play/bots` rusher + random — first two test subjects.
7. `modeling` rule classifier (no ML yet) + smoothing.
8. `policy` rule policy → the full loop closes. **Demo #1 is possible here.**
9. k-means/GNB classifier, corpus builder, classifier eval figures.
10. bandit → Q-learning, learning curves.
11. `evaluation` full sweep, metrics, figures. Report writing starts.
