# Fight trace

The table contains the recorded fight timeline summary. Columns include policy, style/mode counts, guard blocks, exploration rate, reward-related damage, and outcome.

```text
    policy   bot  seed outcome  duration difficulty    tier  player_max_hp  boss_max_hp  boss_dmg  player_dmg  dmg_by_boss  dmg_by_player  switches                                                                         mode_counts                           style_counts  guard_blocks  guard_accepted  converge_time  style_acc  style_unknown_frac  converged  counter_accuracy  aborted error  damage_ratio  advantage  advantage_rate  explore_rate  mode_entropy              style_source
bandit_ucb kiter     0    draw    90.017     medium regular            780         2450     191.0       306.0        191.0          306.0        43 {'reposition': 3.58, 'chase': 64.27, 'ranged': 16.23, 'slam': 3.05, 'shield': 2.88} {'unknown': 4230, 'hit_and_run': 1171}           207              36      23.016667        1.0            0.783188       True               0.3    False            0.624183   0.119974        0.001333           0.0      0.902474 telemetry_rule_classifier
```
