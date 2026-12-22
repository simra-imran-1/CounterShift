# CounterShift

CounterShift is a top-down boss fight built with Python and Pygame for CS-272. The boss
watches how you play, works out your style, and changes how it fights to counter you.

## Install

Python 3.10 or newer is required. Run every command from the project folder.

```bash
git clone https://github.com/simra-imran-1/CounterShift.git
cd CounterShift
pip install -r requirements.txt
```

## Play

```bash
python -m countershift play
```

| Control | Action |
|---|---|
| W A S D | Move |
| Mouse, left click | Aim, attack |
| Space | Dodge (1.2 second cooldown) |
| P / R | Pause / restart |
| Esc or Q | Quit |
| F1 | Show or hide the debug panel |

The screen shows both health bars, your detected style, and the boss's current mode.

Useful options:

- `--difficulty easy`, `medium` or `hard`
- `--policy q_learning` to fight the learning boss instead of the rule-based one
- `--record` to save the fight's data in `data/fights/`

## How the boss adapts

1. **Watch.** The game keeps the last 6 seconds of play: distance to the boss, attack
   rate, movement towards and away from it, and so on.
2. **Classify.** Every half second, threshold rules and a Gaussian Naive Bayes model label
   that window. A style must win 3 of the last 5 checks before the boss accepts it.
3. **Counter.** The boss switches to the mode that punishes the style.

| Style | What it looks like | Boss response |
|---|---|---|
| Aggressive | Stays close and attacks often | Shield and counter, then an area slam, in turn |
| Defensive | Keeps away, stands still, or swings from too far to hit | Ranged shots |
| Hit-and-run | Steps in, attacks, and retreats | Chase |

The boss chases until it has seen enough to pick a style, which takes about 5 seconds.

## The learning boss

`--policy q_learning` replaces the fixed table above with Q-learning. The boss learns which
of its four modes works best for each style and boss-health level. Its reward is the damage
it deals minus the damage it takes.

It starts untrained. The evaluation below trains one and saves it as
`results/q_table.json`. Copy that file to `models/q_table.json` to play against it:

```bash
python -c "import shutil; shutil.copy('results/q_table.json', 'models/q_table.json')"
python -m countershift play --policy q_learning
```

The boss keeps learning from each fight you finish. Add `--fresh` to start it from zero.

## Evaluation

This trains the learning boss for 90 fights, then runs every boss against four scripted
players without opening a window. It takes several minutes.

```bash
python scripts/run_eval.py --seeds 25 --train-fights 90 --workers 2
```

More workers finish sooner, but each one needs about 1 GB of free memory. Use fewer if you
see a memory or paging file error.

It writes `summary.csv`, `q_table.json` and three graphs (`win_rate.png`,
`fight_duration.png`, `adaptation_speed.png`) to `results/`. These files are generated on
your machine and are not stored in the repository.

Boss win rate over 25 fights per pair, on medium difficulty with a 150 second limit:

| Boss | Aggressive bot | Hit-and-run bot | Defensive bot | Random bot |
|---|---|---|---|---|
| Rule-based | 84% | 100% | 100% | 0% |
| Q-learning | 0% | 44% | 96% | 0% |
| Always chase | 0% | 100% | 0% | 0% |
| Always ranged | 0% | 28% | 100% | 0% |
| Always shield | 0% | 0% | 88% | 0% |
| Always slam | 0% | 100% | 0% | 4% |

The rule-based boss is the only one that does well against all three styles. A fight that
reaches the time limit does not count as a win.

Known limits:

- The learning boss never beat the aggressive bot, even after 300 training fights.
- The random bot has no steady style to counter, so most of its fights run out of time.
- These results come from scripted players. Real players are less predictable.

## Retrain the classifier

A trained model is included, so this is optional. The first command creates the training
data, which is not stored in the repository.

```bash
python scripts/generate_corpus.py
python scripts/train_classifier.py
python scripts/eval_classifier.py
```

## Tests

```bash
python -m pytest
```

## Project layout

| Path | Contents |
|---|---|
| `countershift/core`, `entities`, `combat` | Arena, player, boss, and fight rules |
| `countershift/telemetry`, `modeling` | Behaviour tracking and style classifier |
| `countershift/policy` | Rule-based, Q-learning, and fixed-mode bosses |
| `countershift/play`, `render` | Fight loop, scripted players, and the Pygame window |
| `countershift/evaluation` | Fights without a window, metrics, and graphs |
| `configs/base.yaml` | All game and AI settings |
| `scripts/` | Evaluation and training commands |

## Team

Simra Imran, Muhammad Hamza Hashim, and Muhammad Shehryar Azhar