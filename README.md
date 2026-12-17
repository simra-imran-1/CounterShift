# CounterShift

CounterShift is a Python/Pygame top-down boss fight for CS-272. The boss observes a
sliding window of player behaviour, classifies it as aggressive, defensive, or
hit-and-run, and changes between four finite-state modes: chase, ranged, shield/counter,
and area slam.

## Install and run

```bash
pip install -r requirements.txt
python scripts/run_game.py
python scripts/generate_corpus.py
python scripts/train_classifier.py
python scripts/run_eval.py --seeds 25 --train-fights 60
pytest
```

Controls are WASD to move, left mouse to attack, and Space to dodge. The HUD displays
health, the detected style, and the active boss mode. `--policy q_learning` runs the
learning boss; the default is the explainable rule table.

The classifier starts with interpretable threshold rules and can use one Gaussian Naive
Bayes model trained on scripted-bot windows. The rule policy is the static counter-table
baseline. Q-learning uses a 3-by-3 table (style by boss-health bracket), epsilon-greedy
actions, and persists its table between fights. Headless evaluation compares static,
rule-based, and Q-learning bosses. Corpus generation writes
`assets/data/corpus_v1.2.0.csv`; classifier training writes `assets/models/` and
`reports/classifier_eval.json`; evaluation writes `results/summary.csv`,
`results/win_rate.png`, `results/fight_duration.png`, `results/adaptation_speed.png`,
and `results/q_table.json`.

To demo the trained learner, copy `results/q_table.json` to `models/q_table.json`, then run with `--policy q_learning`.

The simulation is pygame-free: `core`, `entities`, `combat`, `telemetry`, `modeling`,
and `policy` can run in headless evaluation. Pygame is confined to `render/`.
