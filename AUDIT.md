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

## Final evaluation result

The required 600-fight sweep completed with zero aborted rows: 25 seeds for each
policy/bot pair at medium difficulty. Values below are boss win rates from
`results/summary.csv`.

| Policy | rusher | kiter | camper | random |
|---|---:|---:|---:|---:|
| static_chase | 0% | 100% | 0% | 0% |
| static_ranged | 0% | 28% | 100% | 0% |
| static_shield | 0% | 0% | 88% | 0% |
| static_slam | 0% | 100% | 0% | 4% |
| rule_based | 84% | 100% | 100% | 0% |
| q_learning | 0% | 44% | 96% | 0% |

Q-learning never beats the rusher; rule-based reaches 84% (40% before it
added a slam after each shield against aggressive players). The random bot is a no-style control and
almost always times out. The separate 25-seed shifter run measured mean response
times of 5.27 s for rule-based and 6.19 s for Q-learning; both share the same
classifier, so this is not a policy comparison. The default fight cap in
`play/fight.py` is 300 s.

Reproducibility commands:

```text
python scripts/generate_corpus.py
python scripts/train_classifier.py
python scripts/run_eval.py --seeds 25 --train-fights 90
pytest
```

Generated corpus, learner state, evaluation CSVs, and graphs are runtime artifacts.

## Live-play check (22 December 2026)

The evaluation above uses the bot path. The playable game adds its own live-play rules
on top of the classifier, and those labelled every defensive player as hit-and-run, so
the boss chased campers instead of shooting them. After the fix, the share of time
(after second 6) each scripted player got the right label in the live path, over 8 fights
each with the rule-based boss, 150 s cap:

| Player | Expected style | Before | After | Main boss counter |
|---|---|---:|---:|---|
| rusher | aggressive | 100% | 100% | shield, then slam |
| camper | defensive | 0% | 100% | ranged |
| kiter | hit_and_run | 90% | 90% | chase |

Known limits: against aggressive players the boss still chases between shields and slams, and players who mix long attack bursts with retreats are
sometimes read as defensive. The figures in this table predate the slam
follow-up, which does not change how styles are detected.
