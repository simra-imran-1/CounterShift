# Classifier window grid

The required grid is `{window_seconds: 4, 5, 6} × {warmup_exclude_seconds: 2, 3, 4}`.
Run the classifier evaluation for each pair and retain the fastest configuration that
keeps live accuracy at or above 0.70.

| window seconds | warmup seconds | live accuracy | convergence time | selected |
|---:|---:|---:|---:|---|
| pending | pending | — | — | pending |
