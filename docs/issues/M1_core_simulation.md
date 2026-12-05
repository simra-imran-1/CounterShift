# M1 — Core simulation foundations

**Labels:** `milestone:M1` `area:core` `priority:high`
**Estimate:** 3–4 days · **Blocks:** everything · **Depends on:** nothing

> Paste this file's content as the issue body on GitHub. Title:
> `M1 · Core simulation foundations (config, clock, rng, events, arena, geometry)`

---

## Goal

Make the foundation real: config loads from YAML, time and randomness are injectable and
deterministic, events flow, and geometry is correct and tested. No gameplay yet.

This milestone has no dependencies and unblocks all three work streams, so it starts first.

## What's in scope

| File | Deliverable |
|---|---|
| `countershift/core/config.py` | `Config.load` / `load_merged` / `get` / `require` / `cfg_hash`, nested dot access, deep-merge |
| `countershift/core/clock.py` | `FixedStepClock` (exact dt, virtual time), `RealTimeClock` (pygame accumulator, dt cap) |
| `countershift/core/rng.py` | seeded, **forkable** streams: `fork("policy")` independent of `fork("bots")` |
| `countershift/core/events.py` | `EventBus` subscribe/emit/drain, the `EventKind` schema |
| `countershift/core/arena.py` | bounds, `resolve_move` (axis-separated wall sliding), distance/direction, LOS stub |
| `countershift/utils/geometry.py` | clamp, lerp, normalize, dot, angle_between, rotate, clamp_vec, move_toward, easings |
| `tests/conftest.py` | `cfg`, `rng`, `arena` fixtures (currently raising) |
| `tests/test_geometry.py` | un-skip and implement all 5 tests |

## Out of scope

Rendering, entities, boss modes, telemetry, any ML. Do not import pygame.

## Acceptance criteria

- [ ] `Config.load("configs/base.yaml")` returns values for `boss.max_hp`, `player.dodge.cooldown`, `telemetry.sample_hz`
- [ ] `Config.load_merged("configs/base.yaml", "configs/exp_qlearning.yaml")` — the overlay wins, base survives
- [ ] `cfg.cfg_hash()` is stable across runs and differs when any value differs
- [ ] `Config.get("does.not.exist", default=5) == 5`; `require` raises `KeyError` naming the full path
- [ ] Two `Rng(7, "bots")` instances produce identical sequences; adding a new stream does not change existing ones
- [ ] `FixedStepClock(dt=1/60)` reports `now` advancing by exactly `dt` per tick; no wall-clock use
- [ ] `resolve_move` slides along a wall instead of sticking, and never leaves the arena
- [ ] `move_toward` never overshoots its target
- [ ] `normalize((0,0))` returns the documented fallback, not NaN
- [ ] **`pytest tests/test_geometry.py` passes with no skips**
- [ ] `./scripts/dev_check.sh` green; the architecture test still passes (no new cross-package imports)
- [ ] No literals for tunable values — everything read from config

## Notes for whoever picks this up

- `tests/test_architecture.py` is already live and will fail if `core/` imports upward, or if
  anything outside `render/` imports pygame. That's intentional — it's the guard rail.
- Determinism is not a nice-to-have here; M10's 840-fight sweep and the replay harness both
  depend on it. If `FixedStepClock` ever touches the wall clock, the evaluation is worthless.
- Geometry: write the tests first. They're already written as docstrings — fill in the bodies,
  then implement. Five small functions, an hour, and every AI feature sits on them.

## Definition of done

`pytest` green including geometry, config loaded from YAML everywhere, `dev_check.sh` clean,
and a one-line note in `docs/08_roadmap.md` marking M1 complete.
