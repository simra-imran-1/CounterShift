# CounterShift — Kickoff Meeting Agenda

**Duration:** 75 minutes · **Attendees:** Simra Imran, Muhammad Hamza Hashim,
Muhammad Shehryar Azhar · **Facilitator:** whoever opens the repo first
**Goal:** leave with every blocking decision made, owners named, and M1 started.

> **The one rule for this meeting:** if a decision isn't settled in its timebox, we keep
> the value already in `configs/base.yaml` and move on. Every open question has a working
> default. No decision here is irreversible — most are one line of YAML. The meeting exists
> to *unblock work*, not to reach perfect answers.

---

## Pre-read (15 minutes, before the meeting)

Do not read everything. Read exactly these three things:

| Read | Why | Time |
|---|---|---|
| [`docs/02_game_design_spec.md`](02_game_design_spec.md) §3–§6 and §10 | what the game is, and the five decisions | 8 min |
| [`docs/08_roadmap.md`](08_roadmap.md) §1–§2 | milestones and the ownership split | 4 min |
| `README.md` "Design decisions worth knowing" | the seven commitments you're inheriting | 3 min |

Skim [`docs/03_ai_core_loop.md`](03_ai_core_loop.md) later, in your own area — not now.

---

## Agenda

| # | Block | Time | Output |
|---|---|---|---|
| 1 | The five blocking decisions | 25 min | each one marked DECIDED in [`decisions.md`](decisions.md) |
| 2 | Ownership + contract freezes | 15 min | A/B/C names written into `CONTRIBUTING.md` |
| 3 | Scope commitment and the cut list | 10 min | everyone says yes out loud to "out of scope" |
| 4 | Working agreements | 10 min | branch names, PR rule, weekly rhythm confirmed |
| 5 | Demo date, milestones, first week | 15 min | M1 owner + start date; issue board live |

---

## Block 1 — The five blocking decisions (25 min, 5 min each)

Full option analysis is in [`decisions.md`](decisions.md). Summaries and recommendations
below; the recommendation is a starting position, not a decree.

### D1 · Dodge: full i-frames or damage reduction? *(blocks M2, M3)*

Config today: `dodge.iframes: 0.18` = **full invulnerability** for the whole dash.

- **A — full i-frames (current).** Dodge = safe. Maximally readable, easy to teach, keeps
  the `dodge_on_telegraph_ratio` feature clean and near-binary for the classifier.
  Risk: panic-dodging is strong, and if it's too strong the boss's telegraphed attacks
  feel decorative.
- **B — 50–60% reduction.** Dodge = trade better. Deeper, but the player can't tell whether
  it worked, and `damage_taken_rate` becomes noisy for the classifier.
- **C — i-frames, but only for the first 0.12 s.** Rewards timing, punishes spam.

**Recommendation: A for v1**, with the 1.2 s cooldown as the real limiter. Revisit at M11
only if playtesting says dodge trivialises the fight. **Why now:** this changes what two
features *mean*, so it must be fixed before M3 builds the window.

### D2 · Should the boss have a neutral beat between modes? *(blocks M2, M6)*

- **A — always, 0.45 s REPOSITION before every mode.** Reads as deliberate thinking, kills
  twitchiness. Risk: stop-start pacing, and it's a free damage window for the player.
- **B — never, switch straight between modes.** Maximum pressure, but switches read as
  glitches and the boss looks random rather than adaptive.
- **C — asymmetric: only after committed modes (SLAM, SHIELD drop), not after CHASE↔RANGED.**

**Recommendation: C.** CHASE→RANGED stays responsive with no dead air; SLAM and SHIELD get
a readable reset that also gives the HUD something honest to display. Costs ~10 lines in the
FSM and makes `mode_entropy` easier to interpret.

### D3 · Do we show raw feature numbers on the HUD? *(blocks M5, M6)*

- **A — always, dimmed.** Convincing to an evaluator, great in the demo video. Clutters.
- **B — F1 debug only.** Clean screen, weaker story.
- **C — plain-language summary by default ("closing distance · attacking often"), raw vector
  on F1.**

**Recommendation: C.** Pillar P1 says the adaptation must be *legible*; "attack_rate 1.7/s"
is not legible to a viewer, "attacking often" is. The raw vector still exists for the
evaluator and the report. Cheap to build, best of both.

### D4 · May the classifier answer "I don't know"? *(blocks M5, M6)*

- **A — yes (`UNKNOWN`), boss falls back to CHASE (current).** Honest; never punishes an
  imagined style. Risk: the first ~4 s look unadaptive.
- **B — no, force the best guess.** Always looks adaptive, sometimes punishes nonsense.
- **C — yes, but with cross-fight memory as the prior.** Clever, extra state, more to explain.

**Recommendation: A**, plus a presentation fix, not a behaviour change: the HUD shows
**"observing…"** instead of "UNKNOWN" during warm-up. Same code, no "looks dumb" risk.

### D5 · Can the boss switch mode mid-telegraph? *(blocks M6, M9)*

- **A — forbidden (current).** Fair and readable. Risk: once a player notices, they can bait
  a wind-up to buy 0.45–0.85 s of guaranteed mode-lock — an exploit.
- **B — allowed, with a penalty.** Dynamic, but a cancelled tell reads as cheating.
- **C — a switch may *restart* a telegraph, never shorten it.** No cancel-to-attack, no
  shorten. The ≥300 ms warning contract survives while the boss can abandon a bad read.

**Recommendation: C.** This is the subtle one and the best 5 minutes of the meeting. It
keeps the fairness promise ("you always get your warning") *and* lets the boss change its
mind, which is the whole point of an adaptive opponent. Implemented as one guard rule:
`telegraph_remaining = max(telegraph_remaining, full_windup)` on any switch.

---

## Block 2 — Ownership and the two contract freezes (15 min)

### Owners

Write names into `CONTRIBUTING.md` today — a table with placeholders is a table that never
gets filled.

| Area | Files | Owner |
|---|---|---|
| A · Simulation & feel | `core/`, `entities/`, `combat/`, `render/` | ______ |
| B · Observation & modeling | `telemetry/`, `modeling/`, `play/bots.py` | ______ |
| C · Adaptation & evaluation | `policy/`, `evaluation/`, `scripts/` | ______ |
| Docs & report | `docs/`, `reports/` | shared, figure-by-figure |

### The two contracts to freeze

Everything else can move. These two are integration boundaries, and changing them later
invalidates saved models and logs.

1. **`core/types.py`** — `WorldSnapshot`, `PlayerSnapshot`, `BossSnapshot`, `Decision`.
   Freeze at end of **M2**. After that, additive changes only (new fields with defaults).
2. **`telemetry/features.py`** — `FEATURE_NAMES` + `FEATURE_SCHEMA_VERSION`.
   Freeze at end of **M3**. Any change to a feature's *meaning* bumps the schema version and
   requires regenerating the corpus.

**Decide now:** who has final say on each contract? (Suggested: the owner of the producing
area; the other two must ask, not edit.)

---

## Block 3 — Scope commitment (10 min)

Say out loud, together, that these are **out** for v1:

multi-boss · extra arenas · sprite art · deep RL (DQN/PPO) · menus · save games ·
networking · audio beyond 3–4 placeholder cues · player abilities beyond attack + dodge.

And that these are **never cut** (from `docs/08_roadmap.md` §3):

static-vs-adaptive comparison · classifier confusion matrix · learning curve · live HUD.

If anyone wants to add something to the "in" list, the same meeting must remove something.
Scope is a fixed budget, not a wish list.

---

## Block 4 — Working agreements (10 min)

| Agreement | Detail |
|---|---|
| Branch per area | `feat/core-sim`, `feat/telemetry-modeling`, `feat/policy-eval` + short topic branches |
| PR rule | never push to `main`; one reviewer; `./scripts/dev_check.sh` must pass |
| Balance vs feel | never in the same commit — they're tuned for different reasons |
| Weekly rhythm | Mon 30 min: pick the week's one figure/mechanic, write the acceptance test first · Wed: everyone runs `dev_check` on the same commit · Fri 20 min: commit one figure or log sample to `reports/`, update the roadmap one line |
| Definition of done | no `NotImplementedError` on the public path · config not literals · invariants tested · numbers visible in a log or figure |
| Communication | decisions go in `docs/decisions.md`, not just chat — chat history is not documentation |

---

## Block 5 — Dates and the first week (15 min)

**Fill in today:**

| Thing | Value |
|---|---|
| Final demo / presentation date | ______ |
| Report due date | ______ |
| Next meeting | ______ |
| M2 gate ("a human has played it") | ______ |

**Assign M1 today.** It has no dependencies and unblocks everyone, so it should start
immediately — ideally finish inside a week:

- `core/config.py` (YAML load, dot access, deep-merge) → `clock.py` → `rng.py` →
  `events.py` → `arena.py`
- `utils/geometry.py` **with `tests/test_geometry.py` written first** (it goes green)
- `conftest.py` fixtures

**Create the board:** three issues, bodies ready to paste from
[`docs/issues/`](issues/README.md) — M1, M2, M3.

---

## Action items (fill in before you leave)

| # | Action | Owner | By when |
|---|---|---|---|
| 1 | Record D1–D5 in `docs/decisions.md` | ______ | today |
| 2 | Write A/B/C names into `CONTRIBUTING.md` | ______ | today |
| 3 | Create M1/M2/M3 issues; add labels; assign M1 | ______ | today |
| 4 | Branch protection on `main` (PR + 1 approval) | ______ | today |
| 5 | Add Hamza + Shehryar as collaborators | ______ | today |
| 6 | Each person reads their area's doc and lists questions | all | before next meeting |
| 7 | M1 merged | ______ | ______ |
| 8 | M2 gate: a human has played the fight and given feedback | all | ______ |

---

## If the meeting goes sideways

- **Someone wants to redesign the boss now.** Note it in `decisions.md` as "post-v1", move on.
  The four modes are chosen because they map to the four counter-strategies the proposal names.
- **The classifier/ML debate restarts.** It's already answered by structure: rule first (M5),
  then k-means/GNB (M7). Nobody has to win the argument today.
- **Someone asks "why not DQN".** Answer: tabular Q + bandit are appropriate at this scale,
  explainable, and train inside a 60-second fight. Deep RL is a slide in the report, not a
  milestone. That's a decision, already made.
