# Fight trace

The table contains the recorded fight timeline summary. Columns include policy, style/mode counts, guard blocks, exploration rate, reward-related damage, and outcome.

```text
    policy   bot  seed outcome  duration difficulty    tier  player_max_hp  boss_max_hp  boss_dmg  player_dmg  dmg_by_boss  dmg_by_player  switches                          mode_counts      style_counts  guard_blocks  guard_accepted converge_time  style_acc  style_unknown_frac  converged  counter_accuracy  aborted error  damage_ratio  advantage  advantage_rate  explore_rate  mode_entropy              style_source
bandit_ucb kiter     0    draw    90.017     medium regular            780         2450     570.0       378.0        570.0          378.0        11 {'reposition': 5.38, 'chase': 84.63} {'unknown': 5401}             0               0          None        NaN                 1.0      False               0.0    False            1.507937   0.576484        0.006404           0.0      0.226337 telemetry_rule_classifier
```

## Decision timeline

        t          kind  actor       mode  amount                                                                      data_json
 0.900000   mode_switch system        NaN     NaN              {"from": "reposition", "reason": "mode self-exit", "to": "chase"}
 1.100000 policy_update system reposition     NaN {"mode": "reposition", "reward": -0.45, "style": "unknown", "terminal": false}
 2.116667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
 3.133333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
 4.150000 policy_update system      chase     NaN      {"mode": "chase", "reward": -18.5, "style": "unknown", "terminal": false}
 4.850000   mode_switch system        NaN     NaN              {"from": "chase", "reason": "mode self-exit", "to": "reposition"}
 5.166667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.45, "style": "unknown", "terminal": false}
 5.750000   mode_switch system        NaN     NaN              {"from": "reposition", "reason": "mode self-exit", "to": "chase"}
 6.183333 policy_update system reposition     NaN {"mode": "reposition", "reward": -0.45, "style": "unknown", "terminal": false}
 7.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
 8.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
 9.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -18.5, "style": "unknown", "terminal": false}
10.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
11.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
12.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
12.800000   mode_switch system        NaN     NaN              {"from": "chase", "reason": "mode self-exit", "to": "reposition"}
13.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.45, "style": "unknown", "terminal": false}
13.700000   mode_switch system        NaN     NaN              {"from": "reposition", "reason": "mode self-exit", "to": "chase"}
14.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.45, "style": "unknown", "terminal": false}
15.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
16.200000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
17.216667 policy_update system      chase     NaN      {"mode": "chase", "reward": -18.5, "style": "unknown", "terminal": false}
18.233333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
19.250000 policy_update system      chase     NaN      {"mode": "chase", "reward": -18.5, "style": "unknown", "terminal": false}
20.266667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
21.283333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
22.300000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
23.316667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
24.250000   mode_switch system        NaN     NaN              {"from": "chase", "reason": "mode self-exit", "to": "reposition"}
24.333333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.45, "style": "unknown", "terminal": false}
25.150000   mode_switch system        NaN     NaN              {"from": "reposition", "reason": "mode self-exit", "to": "chase"}
25.350000 policy_update system reposition     NaN {"mode": "reposition", "reward": -0.45, "style": "unknown", "terminal": false}
26.366667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
27.383333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
28.400000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
29.416667 policy_update system      chase     NaN      {"mode": "chase", "reward": -18.5, "style": "unknown", "terminal": false}
30.433333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
30.500000   mode_switch system        NaN     NaN              {"from": "chase", "reason": "mode self-exit", "to": "reposition"}
31.400000   mode_switch system        NaN     NaN              {"from": "reposition", "reason": "mode self-exit", "to": "chase"}
31.450000 policy_update system reposition     NaN {"mode": "reposition", "reward": -0.65, "style": "unknown", "terminal": false}
32.466667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
33.483333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
33.983333   mode_switch system        NaN     NaN              {"from": "chase", "reason": "mode self-exit", "to": "reposition"}
34.500000 policy_update system reposition     NaN {"mode": "reposition", "reward": -0.45, "style": "unknown", "terminal": false}
34.883333   mode_switch system        NaN     NaN              {"from": "reposition", "reason": "mode self-exit", "to": "chase"}
35.516667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.45, "style": "unknown", "terminal": false}
36.533333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
37.550000 policy_update system      chase     NaN      {"mode": "chase", "reward": -18.5, "style": "unknown", "terminal": false}
38.566667 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
39.583333 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
40.600000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
41.616667 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
42.633333 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
43.650000 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
44.666667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
45.683333 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
46.700000 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
47.716667 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
48.733333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
49.750000 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
50.766667 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
51.783333 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
52.800000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
53.816667 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
54.833333 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
55.850000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
56.866667 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
57.883333 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
58.900000 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
59.916667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
60.933333 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
61.950000 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
62.966667 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
63.983333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
65.000000 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
66.016667 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
67.033333 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
68.050000 policy_update system      chase     NaN      {"mode": "chase", "reward": -18.5, "style": "unknown", "terminal": false}
69.066667 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
70.083333 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
71.100000 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
72.116667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
73.133333 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
74.150000 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
75.166667 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
76.183333 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
77.200000 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
78.216667 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
79.233333 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
80.250000 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
81.266667 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
82.283333 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
83.300000 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
84.316667 policy_update system      chase     NaN      {"mode": "chase", "reward": -0.25, "style": "unknown", "terminal": false}
85.333333 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
86.350000 policy_update system      chase     NaN       {"mode": "chase", "reward": -3.0, "style": "unknown", "terminal": false}
87.366667 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
88.383333 policy_update system      chase     NaN      {"mode": "chase", "reward": -18.5, "style": "unknown", "terminal": false}
89.400000 policy_update system      chase     NaN       {"mode": "chase", "reward": 15.0, "style": "unknown", "terminal": false}
