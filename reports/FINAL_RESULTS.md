# CounterShift final verification

This report is intentionally evidence-based. Source-level implementation is complete;
numeric gates must be regenerated in an environment with the project virtualenv and ML
extras available.

## Reproduction commands

```powershell
python -m pytest -q
ruff check countershift tests scripts
python -m countershift train --difficulty medium
python scripts/run_ablation.py --difficulty medium
python scripts/payoff_matrix.py --difficulty medium --check
python scripts/run_eval.py --seeds 20 --workers 4 --difficulty medium --no-figures
python -m countershift figures
```

## Current evidence

| Area | Status |
|---|---|
| Centralized difficulty and launcher parity | Implemented |
| Schema 1.2 telemetry and classifier validation | Implemented |
| Bounded advantage and honest unknown-style metrics | Implemented |
| Payoff, diagnosis, ablation, trace, and figure tooling | Implemented |
| Ruff | Passing in the development environment |
| Full pytest suite | Must be rerun with a working `.venv` |
| G3–G6 numeric gates | Pending fresh medium sweep and trained artifact |
| G8 human playtesting | Pending three external sessions |

No numeric gate is marked passed without the corresponding generated artifact.

## Latest measured result

- Tests: **111 passed**.
- Known-label classifier accuracy: **0.9901**; macro-F1: **0.9901**.
- LOBO macro-F1: **0.6831–0.9969**, with static shield the weakest held-out policy.
- G4: **failed** for rusher and kiter; camper passed.
- G6: **failed** because learner timeout rates reached **75–100%** in several cells.
- G8: pending external playtest sessions.
