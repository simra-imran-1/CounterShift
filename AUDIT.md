# Implementation audit

The retained code maps to the proposal: simulation/combat/rendering implement F1/F2/F6;
telemetry and `modeling/style_classifier.py` implement F3/F4; static, rule, and
Q-learning policies implement F5; `play/bots.py` implements F7; and the headless
harness plus `scripts/run_eval.py` implement F8.

## Verification status

- F1 done: WASD, attack, dodge cooldown, health bars, projectiles, restart.
- F2 done: chase, ranged, shield/counter, and slam finite-state modes.
- F3 done: sliding distance, attack/dodge rates, and movement/idle features.
- F4 done: thresholds followed by Gaussian Naive Bayes; random is labelled unknown.
- F5 done: rule table and persistent 3x3x4 epsilon-greedy Q-learning.
- F6 done: live style and boss mode HUD; debug policy can cycle modes.
- F7 done: rusher, kiter, camper, and random mover.
- F8 done: headless static/rule/Q-learning comparison with CSV and three figures;
  adaptation-speed is a two-panel figure backed by a separate shifter measurement.

## Balance target result

The required smoke and full evaluations completed with zero aborted rows. The final
config-only shield tuning gives rule-based 40% boss wins against rusher over 25 seeds.
The broader requested balance window was not fully reached: camper remains above the
20–80% target ceiling and the trained learner did not reach the rusher target. No
bot-specific branches or extra policy statistics were added; these are reported as
real limitations of the current shared combat tuning.

Reproducibility commands:

```text
python scripts/generate_corpus.py
python scripts/train_classifier.py
python scripts/run_eval.py --seeds 25 --train-fights 90
```

Generated corpus, learner state, evaluation CSVs, and graphs are runtime artifacts.
