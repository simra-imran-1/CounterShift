# Notebooks

Exploration only. **Nothing load-bearing lives here** — if a notebook produces something
the project depends on, promote it to `scripts/` or `countershift/evaluation/`.

Planned notebooks:
- `01_features_explore.ipynb` — do the features actually separate the bots? (pairplots)
- `02_classifier_trials.ipynb` — rule vs k-means vs GNB vs RF, by hand
- `03_learning_curves.ipynb` — read a sweep index and poke at it
- `04_qtable_inspection.ipynb` — eyeball the learned table

Use the facade, not the internals:

```python
from countershift.api import Sim
sim = Sim.from_config("configs/base.yaml", seed=0)
df = sim.run(policy="q_learning", player="rusher", seconds=60)
df.describe()
```
