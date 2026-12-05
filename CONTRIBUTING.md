# Contributing

Three people, one semester. These rules exist to keep us out of each other's way.

## Ownership (avoid merge conflicts)

| Area | Owner | Files |
|---|---|---|
| Simulation & feel | A | `core/`, `entities/`, `combat/`, `render/` |
| Observation & modeling | B | `telemetry/`, `modeling/`, `play/bots.py` |
| Adaptation & evaluation | C | `policy/`, `evaluation/`, `scripts/` |
| Docs & report | shared | `docs/`, `reports/` |

Assign names to A/B/C in the first team meeting and write them here.

## Two contracts to freeze early

Everything else can move, but these are integration boundaries:

1. **`core/types.py`** — `WorldSnapshot`, `PlayerSnapshot`, `BossSnapshot`, `Decision`.
   Once `play/fight.py` produces them, they are frozen until v1.0.
2. **`telemetry/features.py`** — `FEATURE_NAMES` and `FEATURE_SCHEMA_VERSION`.
   Changing names or *meaning* invalidates trained artifacts; bump the version if you must.

Freeze them at the end of **M2** and **M3** respectively.

## Workflow

```bash
git switch -c feat/boss-slam-mode          # branch per feature, not per person
./scripts/dev_check.sh                     # must pass before you push
git commit -m "combat: slam telegraph + ring damage (M2)"
git push -u origin feat/boss-slam-mode     # open a PR, request one reviewer
```

Never commit to `main` directly. Never commit `models/`, `data/`, or `.parquet` files.

## Commit style

`area: what changed (milestone)` — e.g.
`telemetry: add hit_and_run_index feature (M3)` · `policy: fix UCB normalisation (M8)`

## Rules that matter here

1. **No magic numbers in gameplay code.** Everything tunable goes in `configs/base.yaml`.
2. **Balance and feel never share a commit.** They are tuned for different reasons and
   reverting one should not undo the other.
3. **Import direction is law.** `modeling` must never import `policy` — a test enforces it.
   If you need it, the design is wrong.
4. **Every "never" in the docs gets a test.** If a doc says "never damages before the
   telegraph", there is a test named after it.
5. **Don't silently fall back.** If a guard blocks a decision or a classifier is unsure,
   log it. Silent fallbacks hide the bugs we most need to see.
6. **Report numbers need a `run_id`.** Any figure or number in the report names the sweep
   it came from.

## Before the demo, run

```bash
pytest -q
python -m countershift eval --seeds 5     # smoke: no aborted fights
python -m countershift play               # actually play it, for 5 minutes
```

The third one is not optional. A project about game feel that nobody played is a project
that reads like one.
