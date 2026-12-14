# Pre-stabilization baseline

The source audit recorded these values before the stabilization changes (base config,
six seeds, 90-second cap):

- Live style accuracy: rusher 1.00; camper, kiter, noisy_human, blended 0.00.
- Timeouts: bandit 12/36; Q-learning 12/36; static shield 7/36.
- Switches per fight: bandit approximately 40–71; Q-learning approximately 27–71;
  rule approximately 1–20; static chase approximately 1–14.

Regenerate an executable baseline with:

```powershell
python scripts/run_eval.py --seeds 6 --no-figures --difficulty medium
```

The generated sweep is the authoritative post-change comparison.
