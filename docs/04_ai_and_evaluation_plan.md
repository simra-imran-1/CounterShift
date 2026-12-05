# CounterShift — AI & Evaluation Plan

**Status:** skeleton (v0.1) · This is the doc that maps 1:1 onto the proposal's
"tentative techniques" table, and turns it into a testable plan.

---

## 1. Technique → module → question it answers

| Proposal row | Where it lives | The question the experiment answers |
|---|---|---|
| Boss behavior FSM | `combat/boss_modes.py` | Are the four modes distinct, readable, and individually beatable? |
| Sliding-window features | `telemetry/` | Which features actually separate play styles? (ablation) |
| Player modeling (rules → k-means/NB) | `modeling/` | How much does better modeling buy the boss? |
| Adaptation (rule table) | `policy/rule_policy.py` | Does *fixed* adaptation beat a static boss? (control #2) |
| Adaptation (bandit / Q-learning) | `policy/bandit_policy.py`, `qlearning.py` | Does *learning* beat fixed adaptation? (the headline) |
| Q-learning formulation | `policy/qlearning.py` | Is (style × hp bracket) enough state to be useful? |
| Evaluation | `evaluation/` | Is any of the above statistically real? |

## 2. The comparison ladder (each rung isolates one thing)

```
A. static_*            4 policies, one mode each            → "no adaptation"
B. rule_based          fixed counter table                 → "adaptation, no learning"
C. bandit_ucb          learns mode values per style        → "learning, shallow"
D. q_learning          learns per (style, hp bracket)      → "learning, sequential"
```

Report the ladder, not a single number. A→B is the adaptation gain; B→C→D is the learning
gain. If D does not beat B, that is a legitimate finding and it goes in the report.

## 3. The experiment matrix

| Dimension | Values | Count |
|---|---|---|
| Policies | static_chase, static_ranged, static_shield, static_slam, rule_based, bandit_ucb, q_learning | 7 |
| Bots | rusher, kiter, camper, random, blended, noisy_human | 6 |
| Seeds | 0..19 | 20 |

**840 fights** per full sweep. At ~5 ms/fight headless: under a minute, single core.
Plus a **learning curve** run (30 sequential fights, same bot) which is inherently
sequential and run separately.

## 4. Metrics — defined once (`evaluation/metrics.py`)

| Metric | Definition | Note |
|---|---|---|
| `boss_win_rate` | share of BOSS_WIN | primary outcome |
| `timeout_rate` | share hitting 90 s | a high value = nobody can close; itself a finding |
| `mean_duration` | to kill, timeouts excluded | report pacing separately |
| `damage_ratio` | boss dealt / player dealt | one number for "who wins exchanges" |
| `adaptation_speed` | (a) seconds with >10% exploration, (b) decisions until argmax stops changing | report both — (a) honest, (b) intuitive |
| `mode_entropy` | Shannon entropy of mode-time | the middle is the design target |
| `counter_accuracy` | decisions agreeing with the rule table | disagreement with hand-design = interesting |
| `style_detect_f1` | live classifier vs. bot ground truth | ties modeling to outcome |
| `converge_time` | seconds until exploration decays | the "adaptation speed" of the proposal |

## 5. Statistical honesty (small-sample trap)

A 20-seed run of a Bernoulli outcome has a 95% CI of roughly **±10 points**. That is not
enough to claim a 5-point improvement. Therefore:

- always report the **bootstrap CI**, never a bare percentage;
- use **paired comparisons** (same seed, same bot, static vs adaptive) — pairing removes
  spawn/bot variance and reveals small real gains;
- never compare across different bot mixes;
- if a result is within its CI, say "no measurable difference", not "slightly better".

This section exists because it is the most common way a student AI project overclaims.

## 6. Figures (the argument, as pictures)

| Figure | Expected shape if the project works |
|---|---|
| `fig_01_heatmap_winrate` | each static policy is strong vs. one bot, weak vs. others; adaptive rows are stronger across the board |
| `fig_02_learn_curve` | boss win rate rises over 30 fights for bandit/Q; flat for rule |
| `fig_03_adapt_speed` | learners converge in 5–15 decisions |
| `fig_04_mode_usage` | learners use all four modes; the learned policy *changes* per bot |
| `fig_05_qtable_heatmap` | an intelligible Q-table (not noise, not all-equal) — the "look at its brain" image |
| `fig_06_bandit_bars` | clear per-style preference with sensible visit counts |
| `fig_07_duration_pacing` | adaptive wins are not just wins-by-stalling |
| `fig_08_classifier` | confusion matrix + calibration; H&R recall is the number to watch |
| `fig_09_robustness` | graceful degradation as noise rises; not a cliff |

If `fig_02` is flat, stop and fix learning before writing anything else.

## 7. Known threats to validity (put these in the report's limitations section)

1. **Bots are not people.** Six scripted archetypes cannot span human play. Mitigations:
   blended/noisy bots, robustness curve, and — best of all — a short human session
   recorded in the final week compared qualitatively to the bot results.
2. **Opponent-as-environment RL.** The player's policy is not being optimised; this is not
   self-play and should not be described as such.
3. **Reward shape is a choice.** Damage differential + win bonus + switch penalty is our
   construction; a different reward would learn different things. Ablate one term if time
   allows (e.g. remove the switch penalty and show the mode entropy explode).
4. **Small samples.** 20 seeds ≈ ±10 points on win rate. Use paired tests.
5. **Feature dependence on boss mode.** `damage_taken_rate` partly reflects what the boss
   chose — a feedback loop. Debias the corpus by cycling boss policies.
6. **Classifier label circularity.** Style labels come from the archetype that generated
   the bot, not from human judgement. Human agreement on the labels is untested.
7. **One arena, one boss.** Generality is unknown and not claimed.

## 8. What "success" looks like (define it before we run anything)

Three falsifiable claims we will test:

- **C1.** The rule-based adaptive boss beats the best static boss against ≥3 of 6 bots
  (paired, non-overlapping CIs).
- **C2.** At least one learning policy beats the rule baseline against ≥2 of 6 bots, and
  its learned preference differs from the hand-written table (i.e. it *learned* something).
- **C3.** The classifier exceeds macro-F1 0.75 on held-out *blended* players and keeps
  ≥0.60 under the middle noise level.

If all three fail, the report is "we built the infrastructure and learned X, Y, Z about why
adaptation is hard" — which is still a legitimate and honest outcome, and a better one
than a p-hacked success.

## 9. Ablations worth the time (in priority order)

1. `window_seconds` ∈ {4, 6, 10} — the observer's memory.
2. `mode_min_dwell` ∈ {0.5, 0.9, 1.5} — the "feet adaptive" dial.
3. Feature set: proposal's 4 features vs. the 10-feature vector.
4. Classifier tier: rule / kmeans / gnb / rf (boss policy fixed).
5. Reward: with vs. without the switch penalty (watch mode entropy).
6. γ ∈ {0.90, 0.95, 0.99}, ε-decay ∈ {0.85, 0.95} for Q-learning.
