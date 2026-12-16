# CounterShift audit

The repository was pruned against `docs/09_project_proposal.md`. Generated data,
experiment configurations, launch helpers, replay/corpus/HMM/bandit/guard code,
effects, API plumbing, and unrelated tests/docs were removed. The retained modules
map directly to the proposal: simulation and combat (F1/F2), telemetry and style
classification (F3/F4), static/rule/Q-learning policies (F5), pygame HUD (F6),
four scripted bots (F7), and the evaluation harness/plots (F8).

## Final feature check

- done: F1 — `countershift/play/fight.py` and `countershift/render/`
- done: F2 — `countershift/combat/boss_modes.py` and `countershift/entities/boss.py`
- done: F3 — `countershift/telemetry/behavior_tracker.py` and `features.py`
- done: F4 — threshold + Gaussian Naive Bayes paths in `modeling/style_classifier.py`
- done: F5 — `policy/rule_policy.py`, `static_policy.py`, and `qlearning.py`
- done: F6 — `render/hud.py`
- done: F7 — `play/bots.py` (`rusher`, `kiter`, `camper`, `random_mover`)
- done: F8 — `evaluation/harness.py`, `metrics.py`, and `plots.py`

The simulation remains independent of pygame; rendering is only imported by the play
launcher. Evaluation artifacts belong in the ignored `results/` directory.
