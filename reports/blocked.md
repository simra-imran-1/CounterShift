# Verification items requiring external state

## Measured verification (2026-12-12)

- The full test suite passed: 111 tests, with no skips reported.
- Classifier training passed known-label evaluation: accuracy 0.9901 and macro-F1
  0.9901. LOBO macro-F1 ranged from 0.6831 to 0.9969.
- G4 is not met: the payoff matrix selected SLAM instead of SHIELD for rusher and
  CHASE instead of SLAM for kiter. Camper's intended RANGED counter passed.
- G6 is not met: the 20-seed sweep showed learner timeout rates from 75% to 100%
  across several bot cells and very high guard-block counts.
- G8 still requires three external human playtest sessions; use
  `docs/playtest_protocol.md`.

- The bundled environment must be able to execute `pytest`, `ruff`, and the ML extras.
- G3–G6 require fresh medium-difficulty sweeps and a trained classifier artifact.
- G8 requires three human playtest sessions; use `docs/playtest_protocol.md`.
