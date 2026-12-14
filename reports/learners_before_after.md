# Learner stability

The before/after table must be generated from matched medium-difficulty seed streams.
Use `scripts/trace_fight.py` for a decision timeline and `scripts/run_eval.py` for
timeout and switch-rate aggregates. Numeric gates are intentionally not fabricated.

| policy | timeout rate before | timeout rate after | switches/sec before | switches/sec after |
|---|---:|---:|---:|---:|
| bandit_ucb | pending | pending | pending | pending |
| q_learning | pending | pending | pending | pending |
