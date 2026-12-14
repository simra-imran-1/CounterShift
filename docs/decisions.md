# Decision Log

Every consequential design decision, with reasoning and an owner. The point is that in eight
weeks nobody has to ask "why is it like this?" — and that reversing a decision is a visible
edit, not a quiet drift.

**How to use:** copy the template, add an entry, set status. Never delete an entry; mark it
`SUPERSEDED` and link the new one. Decisions made in chat but not written here do not exist.

| Status | Meaning |
|---|---|
| **DECIDED** | in force; code follows it |
| **OPEN** | blocks work; needs a meeting decision (see `10_kickoff_agenda.md`) |
| **PROPOSED** | written down, awaiting agreement |
| **SUPERSEDED** | replaced — keep for history, link the replacement |

---

## Template

```markdown
### DN · Short title
- **Status:** OPEN | PROPOSED | DECIDED | SUPERSEDED (by DM)
- **Date:** YYYY-MM-DD · **Owner:** name · **Blocks:** milestone(s)
- **Decision:** one sentence, imperative.
- **Why:** the reasoning that survives contact with a reviewer.
- **Cost / risk:** what this makes harder.
- **Reversible?** yes-cost / no. If yes: what changes.
- **Where it lives:** config key / file / test.
```

---

## D1 · Dodge grants full invulnerability for the whole dash

- **Status:** OPEN (kickoff) — recommendation: **DECIDED as written**
- **Date:** 2026-12-05 · **Owner:** ___ · **Blocks:** M2, M3
- **Decision:** a dodge grants complete damage immunity for `dodge.iframes` (0.18 s),
  limited only by the 1.20 s cooldown.
- **Why:** the player must be able to tell instantly whether a dodge worked. That clarity is
  what makes the telegraph → dodge → punish loop teachable in 30 seconds, and it keeps
  `dodge_on_telegraph_ratio` close to a binary signal for the classifier.
- **Cost / risk:** panic-dodging is strong. If it trivialises telegraphed attacks, the boss
  stops feeling dangerous.
- **Reversible?** yes-cost — it changes what two features mean, so reversing after M3 means
  regenerating the corpus and retraining.
- **Where it lives:** `configs/base.yaml → player.dodge.iframes`,
  `entities/player.py`, test `test_dodge_iframes_prevent_damage`.

## D2 · Neutral REPOSITION beat only after committed modes

- **Status:** OPEN (kickoff) — recommendation: **asymmetric (option C)**
- **Decision:** the boss inserts a 0.45 s REPOSITION beat after SLAM and after a SHIELD drop;
  it switches straight between CHASE and RANGED without a pause.
- **Why:** a reset after a committed, punishable action reads as "it recovered and is
  thinking"; a pause between two light modes just reads as lag. This keeps pressure high
  while giving the HUD an honest moment to show the adaptation.
- **Cost / risk:** two switch paths in the FSM instead of one — a small amount of extra state.
- **Reversible?** yes-cost — one guard/FSM rule.
- **Where it lives:** `combat/boss_modes.py`, `boss.general.reposition_time`.

## D3 · Plain-language style summary by default; raw features on F1

- **Status:** OPEN (kickoff) — recommendation: **option C**
- **Decision:** the HUD shows a human sentence ("closing distance · attacking often →
  AGGRESSIVE"); the raw feature vector and policy internals live behind F1.
- **Why:** Pillar P1 (legible adaptation) is about a *viewer*, and "attack_rate 1.7/s" is not
  legible. But the evaluator still needs the numbers, so nothing is hidden — just tiered.
- **Cost / risk:** two HUD paths to maintain; risk of the summary drifting from the real
  numbers, so the summary must be generated from the same values.
- **Reversible?** yes — HUD only.
- **Where it lives:** `render/hud.py`, `docs/05_visuals_and_feel.md` §6.

## D4 · The classifier may answer UNKNOWN; the HUD says "observing…"

- **Status:** OPEN (kickoff) — recommendation: **confirm, plus HUD wording fix**
- **Decision:** `UNKNOWN` is a legal output and the boss falls back to CHASE. The HUD renders
  it as "observing…" rather than "UNKNOWN".
- **Why:** hallucinating a style is worse than admitting ignorance — a wrong guess punishes
  a player for behaviour they never displayed. The wording change removes the only downside
  (looking broken in the first four seconds).
- **Cost / risk:** the first ~4 s of a fight look less adaptive. Acceptable, and honest.
- **Reversible?** yes — classifier output domain.
- **Where it lives:** `modeling/style_classifier.py`, `render/hud.py`.

## D5 · A mode switch may restart a telegraph, never shorten it

- **Status:** OPEN (kickoff) — recommendation: **option C**
- **Decision:** on any switch during a wind-up, the remaining telegraph is reset to the full
  new wind-up: `telegraph_remaining = max(remaining, full_windup)`. Switching may never cancel
  a tell into an attack, and may never reduce the player's warning below 300 ms.
- **Why:** it preserves the fairness contract ("you always get your warning") while letting
  an adaptive boss abandon a bad read — the thing that makes it adaptive rather than scripted.
  It also closes the exploit in the naive "forbid switching" rule, where a player can bait a
  wind-up to buy guaranteed mode-lock.
- **Cost / risk:** slightly more complex guard logic; the boss can be "punished" for starting
  a wind-up it regrets.
- **Reversible?** yes-cost — guard rule + tests.
- **Where it lives:** `policy/guard.py`, `policy/base.py` (guard config), test in
  `test_policy_update.py`.

---

## Decided before kickoff (inherited from the skeleton — challenge them if you disagree)

### D0a · Same body, different brain
- **Status:** DECIDED · **Owner:** skeleton · **Blocks:** M6, M10
- **Decision:** static and adaptive bosses share 100% of the combat code; only the `Policy`
  object differs, and the AI influences the game only through `boss.set_mode()`.
- **Why:** it is the only way the static-vs-adaptive comparison is honest. Two codebases
  would make the headline result unfalsifiable.
- **Where it lives:** `play/fight.py` (tick pipeline), test in `test_architecture.py`.

### D0b · Warm-start learning from the rule table
- **Status:** DECIDED · **Owner:** skeleton · **Blocks:** M8, M9
- **Decision:** the bandit and Q-table are initialised from the counter table (one phantom
  pull per arm / seeded Q values), not from zero.
- **Why:** fight one is already sensible, the demo is good from the start, and any gain over
  the rule baseline is attributable to learning alone.
- **Cost / risk:** a prior can mask a broken learner — always report the no-prior ablation
  alongside the main result.

### D0c · Bots are calibrated, not perfect
- **Status:** DECIDED · **Owner:** skeleton · **Blocks:** M4, M7
- **Decision:** every bot has a reaction delay (≈0.22 s) and aim noise; the corpus mixes two
  archetypes per fight with weight α ∈ [0, 0.5] and jitters per-fight parameters.
- **Why:** a bot that reacts on the telegraph frame teaches a timing no human can produce,
  and four clean clusters produce a classifier that scores 99% offline and fails instantly
  on a person.
- **Where it lives:** `play/bots.py`, `modeling/dataset.py`, `docs/04` §7.

### D0d · Ten features, not four
- **Status:** DECIDED · **Owner:** skeleton · **Blocks:** M3, M7
- **Decision:** ship the proposal's 4 features plus 6 separation features (notably
  `hit_and_run_index` and `range_volatility`), and report the 4-feature ablation.
- **Why:** AGGRESSIVE and HIT_AND_RUN share a mean distance; without a temporal feature they
  are not separable, and that pair is the interesting part of the project.
- **Cost / risk:** more features to explain and defend — answered by the ablation table.

---

## Decisions deliberately deferred

| Question | Deferred to | Why it can wait |
|---|---|---|
| Second boss / arena | post-v1 | content volume, not the thesis |
| DQN / PPO | post-v1 | tabular Q + bandit are appropriate at this scale |
| Sound design beyond 3–4 cues | M11 | readability can carry the fight without audio |
| Difficulty settings for the human player | M11 | one difficulty is enough for the demo |
| Persisting player profiles across sessions | post-v1 | needs the human-session data first |

## Hamza implementation decisions H1-H12

H1: corpus simulation lives in `play/corpus.py`; `modeling/dataset.py` accepts injected runners.
H2: `play/observation.py` is the single live telemetry/classifier integration seam.
H3: missing dodge and telegraph events are derived from snapshot edges without double-counting.
H4: hit-and-run uses radial player speed rather than distance alone.
H5: rule thresholds operate on raw features and are configuration-overridable.
H6: model artifacts own their normalisation contract.
H7: schema mismatches are rejected instead of loading stale models.
H8: corpus writing falls back from Parquet to CSV when `pyarrow` is unavailable.
H9: ambiguous bot labels are retained for evaluation but excluded from supervised training.
H10: live classification runs at the configurable `modeling.classify_interval` cadence.
H11: random and blended bots choose decisions at seeded epochs, not every frame.
H12: kiter behaviour includes a seeded fallback strike so hit-and-run is not boss-mode-specific.

M15: The medium payoff matrix selects CHASE for HIT_AND_RUN. The earlier SLAM mapping
was intuition-driven and is retained only as a fallback; the measured matrix shows
CHASE has the highest kiter advantage.

M16: SHIELD reflects 35% of damage absorbed while guarding. The previous 30-damage
counter produced only a 0.086 advantage margin over the next-best rusher counter;
reflection adds a fair repeated-hit cost without changing player stats, the counter
damage range, or readable telegraph timings.
## M12 — Shield counter tuning

The 20-seed medium payoff matrix showed the intended SHIELD counter for rusher was
slightly behind SLAM (`-0.394` versus `-0.368` advantage). The allowed T4.1 tuning
range permits `counter_damage` from 14 to 30, so SHIELD counter damage was increased
from 22 to 30. Difficulty presets, player stats, and telegraph durations were not
changed. Re-run the payoff matrix and difficulty calibration before declaring G4 pass.

## M13 — Slam radius tuning

The updated payoff matrix still selected CHASE over the intended SLAM response for
kiter by 0.174 advantage. The T4.1 allow-list permits SLAM radius from 140 to 185, so
the radius was increased from 165 to 185 to catch wider retreat paths. Windup,
difficulty presets, player stats, and other mode parameters were unchanged.

## M14 — Slam cooldown tuning

The radius change improved the kiter SLAM advantage but did not produce player or boss
resolution within the 90-second cap. The T4.1 allow-list permits SLAM cooldown from
3.0 to 5.0 seconds, so cooldown was reduced from 4.0 to 3.0 to provide more readable
punish opportunities without changing windup duration or player stats.
