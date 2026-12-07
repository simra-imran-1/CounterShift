# CounterShift — Data & Logging

**Status:** skeleton (v0.1) · The on-disk contract. Write analysis code against this,
not against whatever the logger happens to emit.

Implementation note: the corpus additionally records bot kind, ambiguity, blend weight,
and raw window provenance. Parquet falls back to CSV when `pyarrow` is unavailable, and
the training view exposes only the ten feature columns to prevent leakage.

---

## 1. Why the schema lives in a doc

The corpus, the trained classifiers, the Q-tables, and the report figures are all derived
from logged data. If the schema drifts, every derived artifact silently becomes garbage.
So: **schema is versioned, and loading anything with a mismatched schema is a hard error.**

```yaml
meta.feature_schema: "1.1.0"     # bump on ANY change to a feature's meaning
ARTIFACT_VERSION:    "0.3.0"     # bump on any change to the artifact envelope
```

## 2. Layout

```
data/
  fights/<run_id>/<fight_id>/
    manifest.json      config hash, seed, policy, bot, versions, timestamps
    events.csv         one row per Event
    samples.csv        one row per FeatureVector (== one window)
    outcome.json       result + aggregates
  sweeps/<run_id>/
    index.csv          one row per fight (the analysis table)
    summary.csv        groupby(policy, bot) metrics
assets/data/
  corpus_v1.1.0.parquet     labelled training windows
models/
  style_classifier.joblib
  scaler.json
  q_table.json
  bandit.json
  registry.json
```

## 3. `manifest.json`

```json
{
  "run_id": "2026-12-05T18-22-01_sweep",
  "fight_id": "0007_rusher_q_learning_s03",
  "countershift_version": "0.1.0",
  "feature_schema": "1.1.0",
  "config_hash": "b7f1…",
  "config_path": "configs/exp_qlearning.yaml",
  "seed": 3,
  "rng_streams": { "bots": "…", "policy": "…" },
  "player_kind": "rusher",
  "policy": { "name": "q_learning", "state_file": "models/q_table_exp.json",
              "state_read_only": false },
  "classifier": { "kind": "rule", "smoothed": true },
  "fixed_dt": 0.0166667,
  "created_utc": "2026-12-05T13:22:01Z"
}
```

## 4. `events.csv`

| column | type | notes |
|---|---|---|
| `t` | float | sim seconds |
| `kind` | str | `EventKind` value |
| `actor` | str | `player` / `boss` / `system` |
| `mode` | str | boss mode active at that instant |
| `amount` | float | damage, when applicable |
| `data_json` | str | remaining payload, compact JSON |

One row per event. Roughly 300–800 rows per 60 s fight.

## 5. `samples.csv` — the most important file

One row per **feature window** (~1 per second of fight).

| column | type | notes |
|---|---|---|
| `t` | float | window end time |
| `<FEATURE_NAMES…>` | float | 10 raw features (see `telemetry/features.py`) |
| `style_pred` | str | smoothed classifier output |
| `style_conf` | float | 0..1 |
| `style_true` | str | bot ground truth (`""` for human) |
| `boss_mode` | str | mode during the window |
| `player_hp` / `boss_hp` | float | for context, **not** model input |
| `dist` | float | convenience duplicate of `avg_distance` |

**Leakage guard:** the model may consume only `FEATURE_NAMES`. HP, mode, and predicted
style are diagnostic columns. There is a test that asserts the classifier's input columns
are exactly `FEATURE_NAMES`.

## 6. `outcome.json`

```json
{
  "outcome": "boss_win",
  "duration": 52.4,
  "damage_dealt": 100.0,
  "damage_taken": 431.0,
  "switches": 11,
  "exploration_decisions": 6,
  "guard_blocks": 3,
  "style_counts": { "aggressive": 31, "defensive": 4, "hit_and_run": 8, "unknown": 3 },
  "mode_counts": { "chase": 12.1, "ranged": 8.4, "shield": 15.2, "slam": 9.8, "reposition": 6.9 },
  "converge_time": 18.3,
  "aborted": false
}
```

`mode_counts` is **time in seconds per mode** (not a count) — entropy and pacing metrics
depend on that being time.

## 7. `index.csv` (sweep)

| column | notes |
|---|---|
| `fight_id`, `policy`, `bot`, `seed` | keys; used for paired comparison (policy, bot, seed) |
| `outcome`, `duration` | |
| `boss_dmg`, `player_dmg`, `damage_ratio` | |
| `switches`, `explore_rate`, `guard_blocks` | |
| `converge_time` | null for static policies |
| `mode_entropy` | |
| `style_acc` | predicted vs. ground-truth agreement over the fight |
| `aborted`, `error` | never drop a failed cell — a missing row is a lie |

## 8. Corpus (training data)

`assets/data/corpus_v<schema>.parquet` — one row per window, columns:

`fight_id, seed, archetype, style_label, boss_policy, t_window, <FEATURE_NAMES…>`

Rules:
- **split by `fight_id`**, never by row (adjacent windows are near-duplicates),
- exclude the warm-up windows (first ~4 s) — they teach the model a "just started" player,
- include `boss_policy` so we can check (and debias) mode-dependent features,
- store the seed so any row can be regenerated exactly.

## 9. Retention & hygiene

- `data/` and `models/` are gitignored; `index.csv`, `summary.csv`, and figures are the
  artifacts worth committing (small, and they are the evidence).
- Every sweep gets a timestamped `run_id`; never overwrite a sweep you might cite.
- A `reports/` table must name the `run_id` it came from. Unattributable numbers are how
  a report and its code start disagreeing.
- Anything under 1 MB that a figure depends on should be committed.
