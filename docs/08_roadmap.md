# CounterShift — Roadmap

**Status:** skeleton (v0.1) · Built for three people, one semester, and a hard demo date.
Ordered so that **a demo exists at every checkpoint**. Nothing here is speculative.

---

## 0. Guiding rules

- Each milestone ends in something **runnable and demonstrable**. No milestone is a
  refactor-only milestone.
- **Milestone 2 (playable) comes before any AI.** If the fight is not fun with a
  scripted boss, no amount of learning saves it.
- Every invariant in the docs gets a test as it is built — not afterwards.
- Balance changes and feel changes never share a commit.

## 1. Milestones

| # | Milestone | Deliverable (runnable) | Est. | Owner |
|---|---|---|---|---|
| **M0** | Skeleton | this repo: structure, docs, configs, stubs | done | Simra |
| **M1** | Core + body | `core/`, `utils/geometry`, player + boss body with one static mode | 3–4 d | — |
| **M2** | **Playable fight** ✅ | 4 boss modes + hit resolution + minimal render. **A human can fight it.** *Done 2026-12-05 — see `M2_playtest_log.md`* | 5–7 d | — |
| **M3** | Observation | telemetry window + features; a fight logs `samples.csv` you can read | 2–3 d | — |
| **M4** | Bots | rusher + random + `BotFactory`; both pass their behaviour assertions | 2–3 d | — |
| **M5** | Classifier (rules) | rule classifier + smoothing → live HUD style chip | 2–3 d | — |
| **M6** | **Closed loop (demo #1)** | rule policy drives mode switching. **Adaptive boss exists.** | 2 d | — |
| **M7** | Corpus + ML classifier | 400-fight corpus, k-means + GNB, confusion matrix + calibration | 5–7 d | — |
| **M8** | Bandit | UCB1/ε-greedy + rule prior + persistence; 20-fight learning clip | 3–4 d | — |
| **M9** | Q-learning | tabular Q over (style × hp bracket); Q-heatmap figure | 3–4 d | — |
| **M10** | **Evaluation** | full 840-fight sweep, metrics, all 9 figures | 4–6 d | — |
| **M11** | Feel pass | hitstop, shake, telegraphs, HUD polish, a captioned 60 s demo video | 3–5 d | — |
| **M12** | Report | the document, built from the committed figures | 5–7 d | — |

Total ≈ **7–9 focused weeks**, which is why the skeleton exists on day one.

## 2. Critical path vs. parallel work

```
M1 ─► M2 ─┬─► M3 ─► M4 ─► M5 ─► M6 ─┬─► M8 ─┐
          │                          ├─► M9 ─┼─► M10 ─► M12
          └─────────► M7 ────────────┘        │
          └─► M11 (feel pass can start as soon as M2 is playable)
```

**Three-person split that avoids file conflicts:**

- **A — simulation & feel:** M1, M2, M11. Owns `core/`, `entities/`, `combat/`, `render/`.
- **B — observation & modeling:** M3, M4, M5, M7. Owns `telemetry/`, `modeling/`, `play/bots.py`.
- **C — adaptation & evaluation:** M6, M8, M9, M10. Owns `policy/`, `evaluation/`.
- Report: shared, but whoever owns a figure writes its paragraph.

The two integration points to schedule explicitly: **A→B** (`WorldSnapshot` is final) and
**B→C** (`FeatureVector` + `StyleEstimate` are final). Freeze those before splitting work.

## 3. What ships if time runs short (cut order, last to first)

1. `noisy_human` bot → drop (keep blended).
2. Random Forest → drop (GNB is enough).
3. Q-learning → drop (bandit + rules still tells the whole story).
4. Robustness figure → drop.
5. Screen shake / damage numbers → drop.
6. **Never cut:** static-vs-adaptive comparison, the confusion matrix, the learning curve,
   and the live HUD. Those four are the project.

## 4. Definition of done (per subsystem)

A subsystem is done when:

- [ ] it has no `NotImplementedError` on its public path,
- [ ] its config values come from YAML, not literals,
- [ ] its invariants from the docs have tests,
- [ ] it appears in the tick pipeline and does not import upward,
- [ ] its numbers appear in a log file or a figure somebody looked at.

## 5. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Fight isn't fun → AI story feels hollow | Medium | High | M2 gate: playtest with a human before building AI |
| Classifier overfits bots | High | High | blended + jittered corpus, robustness curve, split by fight |
| Label flicker makes boss look broken | High | Medium | smoothing + dwell guard designed in from the start (M5/M6) |
| Learned policy doesn't beat rules | Medium | Medium | it is a legitimate finding; frame it as a result, not a failure |
| Headless eval too slow | Low | Medium | fixed timestep + no rendering + pooling; 5 ms/fight target |
| Integration conflicts in a 3-person team | Medium | Medium | package ownership above; freeze the two snapshot contracts |
| Demo date crunch | Medium | High | the cut list above; demo #1 exists at M6, weeks before the end |
| Scope creep (second boss, DQN, sound) | High | High | the "Out of scope" table in the design spec is a commitment, not a draft |

## 6. Weekly rhythm that works for this project

- **Mon:** 30 min — pick the week's one figure or one mechanic. Write the acceptance test first.
- **Wed:** integration check — everyone runs `countershift selftest` on the same commit.
- **Fri:** 20 min — commit a figure or a log sample to `reports/`, even if ugly. Evidence
  beats memory. Also: update this roadmap, one line.

## 7. Open decisions to settle in the first team meeting

> **Run [`10_kickoff_agenda.md`](10_kickoff_agenda.md)** — a 75-minute agenda with a
> recommendation for each decision, ownership, dates, and templates for the first three
> issues. Record outcomes in [`decisions.md`](decisions.md); those two files are the
> meeting's whole output.

From `docs/02_game_design_spec.md §10`: dodge i-frames vs. reduction, boss neutral beats,
feature numbers on screen, whether the classifier may say UNKNOWN, whether mid-telegraph
switching is forbidden. Each is a 5-minute decision that unblocks a week of work — settle
them before M2.
