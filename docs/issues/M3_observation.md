# M3 — Observation layer (telemetry)

**Labels:** `milestone:M3` `area:telemetry` `priority:high`
**Estimate:** 2–3 days · **Depends on:** M2 · **Blocks:** M5, M7

> Paste as the issue body. Title: `M3 · Observation — sliding window, 10 features, fight logging`

---

## Goal

Turn a fight into a clean, statistically honest feature stream. After this milestone, one
command produces a `samples.csv` a human can read and reason about.

Nothing in this milestone touches AI. It is measurement only — which is why it can be built
and validated *before* anyone argues about classifiers.

## What's in scope

| File | Deliverable |
|---|---|
| `telemetry/window.py` | `Sample`, `SlidingWindow` ring buffer (fixed capacity, O(1) push) |
| `telemetry/features.py` | `FeatureVector.as_ordered/is_ready/to_row`, `Normaliser` (fit/transform/save/load) |
| `telemetry/window.py` | `FeatureExtractor.extract` + the 10 feature functions |
| `telemetry/behavior_tracker.py` | bus subscriptions → per-sample counters → `Sample` push → `features()` |
| `telemetry/logger.py` | `FightLogger` (events.csv, samples.csv, manifest.json, outcome.json), `SweepIndex` |
| `tests/test_telemetry_features.py` | un-skip and implement all 5 tests |

## Out of scope

Classifiers, policies, plotting. No pygame.

## The ten features (schema v1.1.0)

This list is a contract — see `docs/decisions.md` D0d.

| Feature | Definition | Units |
|---|---|---|
| `avg_distance` | mean player↔boss distance over the window | px |
| `attack_rate` | player attacks started / window duration | /s |
| `dodge_rate` | player dodges started / window duration | /s |
| `idle_ratio` | fraction of samples with `player_speed < idle_speed_eps` | 0–1 |
| `closing_speed` | mean d(distance)/dt | px/s |
| `range_volatility` | stdev of distance | px |
| `attack_after_telegraph_rate` | attacks within `telegraph_reaction_window` of a telegraph, per telegraph | 0–1+ |
| `dodge_on_telegraph_ratio` | share of telegraphs answered with a dodge | 0–1 |
| `damage_taken_rate` | damage taken / window duration | hp/s |
| `hit_and_run_index` | attacks followed by a retreat within `hit_and_run_retreat_window` / attacks | 0–1 |

## Acceptance criteria

- [ ] `SlidingWindow` holds exactly `sample_hz × window_seconds` samples (120 by default) and never grows
- [ ] Sampling is at a fixed 20 Hz **regardless of frame rate** — identical features at 30 fps, 60 fps, and headless
- [ ] Attack/dodge/damage counts are *exact* event counts, not sampled approximations
- [ ] `features()` returns `None` until `min_samples_ready` (20) samples exist
- [ ] **No NaN or inf in any feature, for any window shape** — including a 1-sample window and a perfectly still player
- [ ] All ten features are implemented, named exactly as in `FEATURE_NAMES`, in that order
- [ ] Warm-up windows are identifiable so the corpus builder can exclude them
- [ ] Synthetic-trace tests pass:
  - [ ] a "perfect rusher" trace → low `avg_distance`, high `attack_rate`, low `idle_ratio`, negative `closing_speed`
  - [ ] a "camper" trace → high `avg_distance`, high `idle_ratio`, low `attack_rate`
  - [ ] **burst-then-retreat vs stand-and-trade with identical distance and attack rate → `hit_and_run_index` separates them**
- [ ] `FightLogger` writes `events.csv`, `samples.csv`, `manifest.json`, `outcome.json` with the exact
      columns in `docs/07_data_and_logging.md` §4–§6; atomic (`.tmp` then rename)
- [ ] `manifest.json` contains `config_hash`, `seed`, versions, `feature_schema`
- [ ] A 60 s fight logs in under 100 ms of overhead
- [ ] `FEATURE_SCHEMA_VERSION` bumped if any feature's meaning changed while building
- [ ] `telemetry/features.py` contract frozen at the end of this milestone

## Why the synthetic-trace tests matter more than the code

They are the only way to know a feature means what its name says. If `hit_and_run_index`
cannot separate burst-and-retreat from stand-and-trade in a hand-built trace, it will not
separate AGGRESSIVE from HIT_AND_RUN in a real fight — and that pair is the whole point of
the project. Write those two traces *first*; the implementation follows from them.

## Watch out for

- `damage_taken_rate` partly reflects what the *boss* chose to do. That's a feedback loop into
  the classifier. Log `boss_mode` per window so the corpus builder can debias it (M7).
- Guard every division: a window with zero telegraphs makes `dodge_on_telegraph_ratio` 0/0.
  Define it as 0.0 and move on — but write the test that pins that choice.
- Keep the ring buffer free of per-sample object churn; this runs 20× a second for 90 s.

## Definition of done

A single logged fight produces a `samples.csv` whose rows a human can sanity-check against
what they remember doing — and the three synthetic-trace tests are green.
