# Smoke checklist

Run from the repository root:

```powershell
python -m countershift --help
python -m countershift --headless play --policy rule_based --seed 1
python -m countershift eval --seeds 1 --difficulty medium
python -m countershift curve --policy q_learning --bot kiter --fights 3 --fresh
python -m countershift train --fights 8 --difficulty medium
python scripts/doctor.py
```

GUI items (`play`, `replay`, and frame capture) require pygame and a display or SDL
dummy driver; append the actual output and traceback here when they are executed.
