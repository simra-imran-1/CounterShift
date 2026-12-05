# CounterShift — Architecture

**Status:** skeleton (v0.1) · Dependency rules, data flow, and the invariants that keep
this project maintainable by three people in one semester.

---

## 1. Layering (imports point downward only)

```
                    ┌──────────────────────────────────────────┐
                    │  render/   (pygame — ONLY here)          │
                    └───────────────────▲──────────────────────┘
                                        │ reads snapshots
┌───────────────┐   ┌───────────────────┴──────┐   ┌─────────────────────┐
│ evaluation/   │──►│  play/  (Fight, Session) │◄──│  __main__ / api     │
└───────┬───────┘   └───────┬──────────┬───────┘   └─────────────────────┘
        │                   │          │
        │           ┌───────▼────┐  ┌──▼──────────────┐
        │           │  policy/   │  │  telemetry/     │
        │           └───────┬────┘  └──┬──────────────┘
        │                   │          │
        │           ┌───────▼──────────▼──────┐
        │           │  modeling/              │
        │           └───────┬─────────────────┘
        │                   │
        │           ┌───────▼──────────────────────────────┐
        └──────────►│  combat/  ──►  entities/  ──►  core/ │
                    └──────────────────────────────────────┘
                                          persistence/ ──► (models on disk)
```

| Package | May import | Must NOT import |
|---|---|---|
| `core` | stdlib | everything else |
| `entities` | core, utils | combat, policy, render |
| `combat` | core, entities, utils | policy, telemetry, render |
| `modeling` | core, telemetry, utils | **policy** (the observer must not know the actor) |
| `telemetry` | core, utils | policy, render |
| `policy` | core, telemetry, modeling | render, entities internals |
| `play` | everything except `render` | render |
| `render` | everything (read-only) | — |
| `evaluation` | everything except render | render |

**The load-bearing invariant:** `modeling` cannot import `policy`. The classifier must
never know what the boss intends — otherwise a "style prediction" can leak the boss's own
mode and the classifier quietly becomes a mode-detector, which would invalidate the
central claim. Enforce with a test (`tests/test_architecture.py`, import-graph check).

## 2. Per-frame data flow (the only objects that cross boundaries)

```python
Intent          entities.intent      input/bot → player
WorldSnapshot   core.types           fight → render / HUD / policy / telemetry
PlayerSnapshot  core.types           inside WorldSnapshot
BossSnapshot    core.types           inside WorldSnapshot
FeatureVector   telemetry.features   tracker → classifier → policy → logger
Decision        core.types           policy → guard → boss
IntervalReport  policy.base          fight → policy (learning feedback)
Event           core.events          combat → bus → logger / HUD / audio
```

All are plain, frozen, allocation-cheap value objects. Nothing passes a live entity across
a boundary — entities are mutable, snapshots are not. That is what makes rendering and
logging side-effect-free and replay-safe.

## 3. The tick pipeline

See `countershift/play/fight.py` for the normative 12-step order. The three rules that
matter most:

1. AI never runs per frame — 20 Hz sampling, 1 Hz decisions.
2. AI touches the world only via `boss.set_mode()`.
3. Render/logging are read-only consumers of the snapshot.

## 4. Determinism contract

A fight is a pure function of `(config, seed, player_controller, policy)`.

- All randomness: `core.rng.Rng` with named streams (`fork("policy")`, `fork("bots")`, …).
  Adding a new consumer must never reshuffle an existing experiment.
- All time: `core.clock.Clock`. Nothing else imports `time` or `pygame.time`.
- Fixed timestep for sim; real-time is an accumulator on top.
- Replays record **intents** and must reproduce bit-identically; a divergence is a bug.

## 5. Storage layout

```
configs/            base + one file per experiment (never edit base for an experiment)
assets/data/        generated corpus (parquet) — gitignored if >5 MB
models/             learned artifacts, versioned + schema-checked (gitignored)
data/fights/<run>/  per-fight logs: manifest.json, events.csv, samples.csv, outcome.json
data/sweeps/<run>/  index.csv for a sweep
reports/figures/    generated figures (gitignored; regenerable from index.csv)
notebooks/          exploration only — nothing load-bearing
```

Every saved artifact carries `(artifact, version, feature_schema, config_hash, created)`.
A `feature_schema` mismatch is a **hard error**, a `config_hash` mismatch is a warning.
Silently loading a stale Q-table is the fastest way to publish a wrong number.

## 6. Performance budgets

| Path | Budget | Notes |
|---|---|---|
| Sim tick | <0.5 ms | pure math, no allocation in the hot loop |
| Feature extraction | <1 ms @20 Hz | pure Python over 120 samples is fine |
| Headless 60 s fight | <10 ms | enables 840-fight sweeps in under a minute |
| Render frame | <8 ms | 60 fps at 1080p windowed |
| FX update | <0.2 ms @100 effects | fixed cap 512 |

Use fixed-size pools for projectiles, ring buffers for telemetry, and pre-rendered text
caches in the HUD. Do **not** reach for numpy in the sim — per-call overhead dominates at
these sizes. numpy/pandas belong in modeling and evaluation.

## 7. Where to add things (recipes)

| "I want to…" | Do this |
|---|---|
| Tune a number | `configs/base.yaml` — never a literal in code |
| Add a boss mode | new class in `combat/boss_modes.py` + `BossMode` enum + silhouette + colour |
| Add a feature | `telemetry/features.py` (name + doc + version bump) → extractor → corpus |
| Add a policy | subclass the `Policy` protocol in `policy/`, register in `PolicyFactory` |
| Add a bot | `play/bots.py` + an assertion test for the behaviour it claims |
| Add a figure | `evaluation/plots.py`, name it `fig_NN_name` |
| Record a demo clip | `--record` → `play/replay.py` → `countershift replay --speed 0.5` |

## 8. Testing strategy

| Layer | What to test | Example |
|---|---|---|
| `utils` | pure math | `normalize((0,0)) == (1,0)`; `move_toward` never overshoots |
| `combat` | mechanics invariants | slam never damages before its telegraph completes |
| `entities` | cooldown/i-frame rules | dodge during i-frames takes 0 damage |
| `telemetry` | feature correctness | a synthetic "perfect rusher" trace yields `avg_distance` low, `attack_rate` high |
| `modeling` | smoothing behaviour | `agg,agg,def,agg,agg` does not report DEFENSIVE |
| `policy` | update rules | one Q-update with known reward moves the cell by the exact TD amount |
| `play` | determinism | same seed twice → identical outcome; replay divergence == 0 frames |
| `evaluation` | metric definitions | a hand-built frame produces the hand-computed metric |
| `architecture` | import rules | `modeling` does not import `policy`; only `render` imports pygame |

**Rule:** every invariant written in these docs gets a test. The docs say "never" in
about fifteen places; each "never" should be a failing test if violated.
