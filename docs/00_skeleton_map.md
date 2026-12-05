# Skeleton Map

**Generated from the tree** — regenerate with `python scripts/gen_skeleton_map.py`.

- **76** Python modules, **7457** lines
- **134** `NotImplementedError` markers, **45** `TODO(build)` notes
- **11** design docs, **1661** lines

Every module defines its interface, its invariants, and its implementation notes.
None contain gameplay logic yet. That is the deliverable of this phase.

## Module inventory

| Module | Lines | Stubs | Build notes |
|---|---:|---:|---:|
| `countershift/__init__.py` | 28 | 0 | 0 |
| `countershift/__main__.py` | 146 | 7 | 6 |
| `countershift/api.py` | 52 | 4 | 0 |
| `countershift/combat/__init__.py` | 1 | 0 | 0 |
| `countershift/combat/boss_modes.py` | 343 | 1 | 0 |
| `countershift/combat/resolution.py` | 72 | 0 | 0 |
| `countershift/combat/spawn.py` | 38 | 1 | 1 |
| `countershift/core/__init__.py` | 1 | 0 | 0 |
| `countershift/core/arena.py` | 173 | 0 | 0 |
| `countershift/core/clock.py` | 130 | 5 | 0 |
| `countershift/core/config.py` | 146 | 0 | 0 |
| `countershift/core/events.py` | 136 | 0 | 0 |
| `countershift/core/rng.py` | 85 | 0 | 0 |
| `countershift/core/types.py` | 147 | 0 | 0 |
| `countershift/entities/__init__.py` | 1 | 0 | 0 |
| `countershift/entities/boss.py` | 338 | 0 | 0 |
| `countershift/entities/intent.py` | 36 | 0 | 0 |
| `countershift/entities/player.py` | 265 | 0 | 0 |
| `countershift/entities/projectile.py` | 124 | 0 | 0 |
| `countershift/evaluation/__init__.py` | 1 | 0 | 0 |
| `countershift/evaluation/harness.py` | 85 | 2 | 2 |
| `countershift/evaluation/metrics.py` | 84 | 8 | 0 |
| `countershift/evaluation/plots.py` | 82 | 10 | 0 |
| `countershift/modeling/__init__.py` | 1 | 0 | 0 |
| `countershift/modeling/dataset.py` | 70 | 3 | 1 |
| `countershift/modeling/evaluate_model.py` | 53 | 5 | 2 |
| `countershift/modeling/style_classifier.py` | 206 | 13 | 4 |
| `countershift/persistence/__init__.py` | 1 | 0 | 0 |
| `countershift/persistence/store.py` | 71 | 3 | 1 |
| `countershift/play/__init__.py` | 1 | 0 | 0 |
| `countershift/play/bots.py` | 119 | 4 | 5 |
| `countershift/play/fight.py` | 394 | 0 | 0 |
| `countershift/play/replay.py` | 63 | 4 | 2 |
| `countershift/play/session.py` | 71 | 4 | 1 |
| `countershift/policy/__init__.py` | 1 | 0 | 0 |
| `countershift/policy/bandit_policy.py` | 112 | 8 | 2 |
| `countershift/policy/base.py` | 103 | 1 | 1 |
| `countershift/policy/guard.py` | 79 | 3 | 2 |
| `countershift/policy/qlearning.py` | 113 | 9 | 1 |
| `countershift/policy/rule_policy.py` | 79 | 4 | 1 |
| `countershift/render/__init__.py` | 9 | 0 | 0 |
| `countershift/render/app.py` | 277 | 0 | 0 |
| `countershift/render/arena_view.py` | 215 | 0 | 0 |
| `countershift/render/fx.py` | 169 | 0 | 0 |
| `countershift/render/hud.py` | 240 | 0 | 0 |
| `countershift/render/input.py` | 61 | 0 | 0 |
| `countershift/render/theme.py` | 122 | 0 | 0 |
| `countershift/telemetry/__init__.py` | 1 | 0 | 0 |
| `countershift/telemetry/behavior_tracker.py` | 66 | 5 | 1 |
| `countershift/telemetry/features.py` | 135 | 5 | 2 |
| `countershift/telemetry/logger.py` | 81 | 6 | 2 |
| `countershift/telemetry/window.py` | 111 | 11 | 2 |
| `countershift/utils/__init__.py` | 5 | 0 | 0 |
| `countershift/utils/geometry.py` | 113 | 0 | 0 |
| `countershift/utils/logging.py` | 28 | 2 | 1 |
| `scripts/capture_frames.py` | 70 | 0 | 0 |
| `scripts/gen_skeleton_map.py` | 96 | 2 | 1 |
| `scripts/make_corpus.py` | 25 | 1 | 1 |
| `scripts/make_plan_doc.py` | 423 | 0 | 0 |
| `scripts/play_headless.py` | 96 | 0 | 0 |
| `scripts/run_eval.py` | 33 | 1 | 1 |
| `scripts/run_game.py` | 56 | 0 | 0 |
| `scripts/run_learning_curve.py` | 24 | 1 | 1 |
| `scripts/train_classifier.py` | 24 | 1 | 1 |
| `tests/__init__.py` | 0 | 0 | 0 |
| `tests/conftest.py` | 38 | 0 | 0 |
| `tests/test_architecture.py` | 91 | 0 | 0 |
| `tests/test_classifier_smoothing.py` | 28 | 0 | 0 |
| `tests/test_combat_invariants.py` | 256 | 0 | 0 |
| `tests/test_core.py` | 209 | 0 | 0 |
| `tests/test_determinism.py` | 26 | 0 | 0 |
| `tests/test_geometry.py` | 107 | 0 | 0 |
| `tests/test_metrics.py` | 23 | 0 | 0 |
| `tests/test_policy_update.py` | 40 | 0 | 0 |
| `tests/test_render_smoke.py` | 76 | 0 | 0 |
| `tests/test_telemetry_features.py` | 32 | 0 | 0 |

## Design docs

| Doc | Lines |
|---|---:|
| `docs/00_skeleton_map.md` | 119 |
| `docs/02_game_design_spec.md` | 138 |
| `docs/03_ai_core_loop.md` | 271 |
| `docs/04_ai_and_evaluation_plan.md` | 126 |
| `docs/05_visuals_and_feel.md` | 150 |
| `docs/06_architecture.md` | 143 |
| `docs/07_data_and_logging.md` | 147 |
| `docs/08_roadmap.md` | 106 |
| `docs/09_project_proposal.md` | 96 |
| `docs/10_kickoff_agenda.md` | 215 |
| `docs/decisions.md` | 150 |

## Implementation entry points, in order

| Milestone | First file to open |
|---|---|
| M1 core | `core/config.py` → `clock.py` → `rng.py` → `events.py` → `arena.py` |
| M1 geometry | `utils/geometry.py` (write the tests first) |
| M2 body | `entities/player.py` → `boss.py` |
| M2 modes | `combat/boss_modes.py` → `resolution.py` → `spawn.py` |
| M2 render | `render/app.py` → `arena_view.py` → `theme.py` → `hud.py` |
| M3 observe | `telemetry/window.py` → `features.py` → `behavior_tracker.py` |
| M4 bots | `play/bots.py` |
| M5 classify | `modeling/style_classifier.py` (RuleClassifier + smoothing first) |
| M6 loop | `play/fight.py` → `policy/rule_policy.py` → `policy/guard.py` |
| M7 corpus | `modeling/dataset.py` |
| M8 bandit | `policy/bandit_policy.py` |
| M9 Q-learning | `policy/qlearning.py` |
| M10 eval | `evaluation/harness.py` → `metrics.py` → `plots.py` |
