# Feature diagnosis

Generated from the same fight harness used by evaluation.

## balanced / static_slam

| feature | mean | std | p10 | p50 | p90 |
|---|---:|---:|---:|---:|---:|
| avg_distance | 131.0533 | 34.8280 | 87.7406 | 125.1189 | 182.8389 |
| attack_rate | 1.3260 | 0.7944 | 0.0000 | 1.3333 | 2.3333 |
| dodge_rate | 0.1456 | 0.1557 | 0.0000 | 0.1667 | 0.3333 |
| idle_ratio | 0.0024 | 0.0053 | 0.0000 | 0.0000 | 0.0083 |
| closing_speed | -2.5449 | 21.0624 | -29.7590 | -2.0064 | 25.4832 |
| range_volatility | 73.2516 | 24.7866 | 46.3283 | 67.0893 | 112.9793 |
| attack_after_telegraph_rate | 0.6059 | 0.3414 | 0.0000 | 0.6667 | 1.0000 |
| dodge_on_telegraph_ratio | 0.2437 | 0.2599 | 0.0000 | 0.2500 | 0.5000 |
| damage_taken_rate | 3.0731 | 2.9165 | 0.0000 | 2.5000 | 7.5000 |
| hit_and_run_index | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| approach_frac | 0.5038 | 0.0981 | 0.3750 | 0.5083 | 0.6250 |
| retreat_frac | 0.4862 | 0.0975 | 0.3667 | 0.4833 | 0.6167 |
| engage_frac | 0.5053 | 0.1610 | 0.2908 | 0.5000 | 0.7333 |
| attacks_per_approach | 2.1706 | 1.2511 | 0.0000 | 2.2500 | 3.6667 |
| punish_attack_ratio | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| retreat_after_attack | 0.4994 | 0.2790 | 0.0000 | 0.5333 | 0.8333 |
| corner_frac | 0.3543 | 0.2684 | 0.0250 | 0.2917 | 0.7675 |

Raw corpus windows: 410.
Label histogram: {'unknown': 410}

## berserker / static_chase

| feature | mean | std | p10 | p50 | p90 |
|---|---:|---:|---:|---:|---:|
| avg_distance | 49.5907 | 6.0237 | 48.0000 | 48.0000 | 48.0000 |
| attack_rate | 3.0036 | 0.1173 | 2.8333 | 3.0000 | 3.1667 |
| dodge_rate | 0.7268 | 0.0848 | 0.6667 | 0.6667 | 0.8333 |
| idle_ratio | 0.0124 | 0.0082 | 0.0000 | 0.0083 | 0.0250 |
| closing_speed | -2.9737 | 10.9598 | -0.0000 | 0.0000 | 0.0000 |
| range_volatility | 3.5979 | 13.2022 | 0.0000 | 0.0000 | 0.0000 |
| attack_after_telegraph_rate | 0.9785 | 0.0645 | 0.8000 | 1.0000 | 1.0000 |
| dodge_on_telegraph_ratio | 0.9193 | 0.1008 | 0.8000 | 1.0000 | 1.0000 |
| damage_taken_rate | 10.4839 | 1.5176 | 8.1818 | 10.0000 | 12.5000 |
| hit_and_run_index | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| approach_frac | 1.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| retreat_frac | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| engage_frac | 0.9884 | 0.0434 | 1.0000 | 1.0000 | 1.0000 |
| attacks_per_approach | 8.8384 | 4.4078 | 4.5000 | 8.5000 | 18.0000 |
| punish_attack_ratio | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| retreat_after_attack | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| corner_frac | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

Raw corpus windows: 410.
Label histogram: {'aggressive': 410}

## opportunist / static_shield

| feature | mean | std | p10 | p50 | p90 |
|---|---:|---:|---:|---:|---:|
| avg_distance | 139.0562 | 37.7724 | 84.0965 | 153.1695 | 181.9431 |
| attack_rate | 0.5501 | 0.1733 | 0.3333 | 0.5000 | 0.8333 |
| dodge_rate | 0.1485 | 0.1345 | 0.0000 | 0.1667 | 0.3333 |
| idle_ratio | 0.0023 | 0.0040 | 0.0000 | 0.0000 | 0.0083 |
| closing_speed | -2.1381 | 13.4031 | -18.9793 | -0.8962 | 14.4282 |
| range_volatility | 46.3709 | 12.8703 | 28.4032 | 47.9852 | 63.7351 |
| attack_after_telegraph_rate | 0.3195 | 0.4098 | 0.0000 | 0.0000 | 1.0000 |
| dodge_on_telegraph_ratio | 0.5894 | 0.4780 | 0.0000 | 1.0000 | 1.0000 |
| damage_taken_rate | 1.6524 | 2.1166 | 0.0000 | 0.0000 | 5.0000 |
| hit_and_run_index | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| approach_frac | 0.1162 | 0.0949 | 0.0084 | 0.0924 | 0.2667 |
| retreat_frac | 0.8318 | 0.1069 | 0.6825 | 0.8417 | 0.9664 |
| engage_frac | 0.3846 | 0.2664 | 0.1167 | 0.2583 | 0.8250 |
| attacks_per_approach | 1.4091 | 0.6919 | 0.6667 | 1.3333 | 2.0000 |
| punish_attack_ratio | 0.3136 | 0.2097 | 0.0000 | 0.3333 | 0.5000 |
| retreat_after_attack | 0.8525 | 0.1972 | 0.5000 | 1.0000 | 1.0000 |
| corner_frac | 0.6371 | 0.3565 | 0.1417 | 0.6375 | 1.0000 |

Raw corpus windows: 410.
Label histogram: {'hit_and_run': 410}

## turtle / static_ranged

| feature | mean | std | p10 | p50 | p90 |
|---|---:|---:|---:|---:|---:|
| avg_distance | 208.4428 | 16.5874 | 188.6406 | 202.9383 | 233.4481 |
| attack_rate | 0.2355 | 0.1902 | 0.0000 | 0.1667 | 0.5000 |
| dodge_rate | 0.6756 | 0.1215 | 0.6667 | 0.6667 | 0.8333 |
| idle_ratio | 0.5652 | 0.0855 | 0.4742 | 0.5333 | 0.7000 |
| closing_speed | -1.0921 | 9.1867 | -14.9994 | 0.1050 | 11.8704 |
| range_volatility | 39.4640 | 2.5862 | 35.6523 | 39.6216 | 42.5965 |
| attack_after_telegraph_rate | 0.2624 | 0.2427 | 0.0000 | 0.2500 | 0.6000 |
| dodge_on_telegraph_ratio | 0.9678 | 0.0743 | 0.8000 | 1.0000 | 1.0000 |
| damage_taken_rate | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| hit_and_run_index | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| approach_frac | 0.2836 | 0.0777 | 0.2104 | 0.2656 | 0.4125 |
| retreat_frac | 0.7164 | 0.0777 | 0.5875 | 0.7344 | 0.7896 |
| engage_frac | 0.0146 | 0.0166 | 0.0000 | 0.0083 | 0.0417 |
| attacks_per_approach | 0.3855 | 0.4474 | 0.0000 | 0.2500 | 0.7500 |
| punish_attack_ratio | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| retreat_after_attack | 0.6453 | 0.4507 | 0.0000 | 1.0000 | 1.0000 |
| corner_frac | 0.1768 | 0.2632 | 0.0000 | 0.0000 | 0.5600 |

Raw corpus windows: 410.
Label histogram: {'defensive': 410}
