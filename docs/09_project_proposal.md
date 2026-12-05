# CounterShift — Project Proposal (CS-272)

**Course:** CS-272 Artificial Intelligence
**Instructor:** Dr. Mehwish Awan
**Date:** 28 October 2026
**Department of Computing**

| Team member | CMS ID |
|---|---|
| Simra Imran | 546831 |
| Muhammad Hamza Hashim | 571509 |
| Muhammad Shehryar Azhar | 570992 |

---

## Problem Statement

In most video games, boss enemies follow fixed and scripted behavior. Once a player learns
the pattern, the fight becomes predictable and too easy — meaning aggressive players win by
rushing the boss, and cautious players win by waiting for openings and striking at the right
moments. Because the boss never responds to how the player is fighting, the challenge is the
same for everyone. It is too easy for some players and frustrating for others.

An adaptive opponent addresses this problem. If the boss can recognize the player's fighting
style and change its own strategy in response, every fight becomes unique and appropriately
challenging. This project explores that idea as a practical AI problem, combining player
modeling (understanding the player) with decision-making (choosing a counter-strategy), and
shows how lightweight AI techniques can make game opponents more engaging.

## Description

We will build a 2D top-down boss fight in Python using Pygame. The player moves around a
single arena (WASD), attacks, and uses a cooldown-based dodge. The boss has several behavior
modes, such as chase/melee, ranged, defensive/shield, and area slam.

While the fight runs, the game continuously logs the player's behavior over a sliding time
window: average distance to the boss, attack frequency, dodge frequency, and movement versus
idle time. A player-style classifier uses these features to label the player as aggressive,
defensive, or hit-and-run. An adaptation module then selects the boss's next behavior mode
every 1–2 seconds, learning which counter-strategy works best against the detected style.
For example, a shield-and-counter mode against rushers, or a ranged mode against campers.

The detected player style and the boss's current mode are shown on screen, so the adaptation
is visible during the demo. To measure effectiveness, the game also runs in headless mode
(no rendering, accelerated time) against scripted player bots, which lets us compare a static
boss with the adaptive boss over hundreds of fights.

## Features

- Playable 2D top-down arena with player movement, attack, dodge (with cooldown), health bars,
  and projectiles, drawn with simple shapes.
- Multi-mode boss with 3–4 distinct behaviors (chase, ranged, shield/counter, area slam).
- Real-time player behavior logging over a sliding window.
- Player-style classification (aggressive / defensive / hit-and-run).
- Adaptive boss decision-making that improves its choice of strategy during and across fights.
- Live on-screen display of detected player style and current boss mode.
- Scripted player bots (rusher, kiter, camper, random mover) for repeatable testing.
- Headless simulation and evaluation with graphs of win rate, fight duration, and adaptation
  speed, comparing static versus adaptive bosses.

## Tentative Techniques

| Component | Technique | Purpose |
|---|---|---|
| Boss behavior | Finite state machine | Switch between boss modes (chase, ranged, shield, slam) |
| Feature extraction | Sliding-window statistics | Convert gameplay into features (distance, attack rate, dodge rate) |
| Player modeling | Threshold rules, then k-means clustering or Naive Bayes (scikit-learn) | Classify the player's fighting style |
| Adaptation (baseline) | Rule-based counter table | Guaranteed working adaptive boss |
| Adaptation (learning) | Multi-armed bandit (ε-greedy / UCB) or tabular Q-learning | Learn the best counter-strategy per player style |
| Q-learning formulation | State = player style × boss health bracket; action = boss mode; reward = damage dealt to player minus damage taken | Keep the Q-table small and learning fast |
| Evaluation | Headless simulation against scripted bots | Measure win rate, fight length, and adaptation speed |

## Tech Stack

Python, Matplotlib, NumPy, Pygame, scikit-learn, pandas.

---

## How the repository maps to this proposal

| Proposal element | Implementation home |
|---|---|
| Pygame 2D arena, movement, attack, dodge, projectiles, health bars | `entities/`, `combat/`, `render/` |
| Multi-mode boss (4 behaviors) | `combat/boss_modes.py` |
| Sliding-window behavior logging | `telemetry/window.py`, `behavior_tracker.py` |
| Player-style classification | `modeling/style_classifier.py` |
| Rule-based counter table | `policy/rule_policy.py` |
| Multi-armed bandit | `policy/bandit_policy.py` |
| Tabular Q-learning | `policy/qlearning.py` |
| Live style + mode display | `render/hud.py` |
| Scripted player bots | `play/bots.py` |
| Headless simulation, graphs | `evaluation/`, `play/fight.py` (`--headless`) |

Full design documentation: `docs/02_game_design_spec.md` (game), `docs/03_ai_core_loop.md`
(AI), `docs/04_ai_and_evaluation_plan.md` (experiments), `docs/06_architecture.md`
(code structure), `docs/08_roadmap.md` (plan).
