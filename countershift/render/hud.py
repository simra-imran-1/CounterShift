"""On-screen information design — and the demo's whole argument.

WHY THIS EXISTS
    The proposal requires the detected style and current boss mode to be visible. That
    requirement is the project's biggest presentational asset: for most games an
    adaptive boss's reasoning is invisible, so nobody believes it is adapting. Here the
    reasoning is the entertainment.

LAYOUT (logical 960x600)
    ┌──────────────────────────────────────────────────────────────────────────┐
    │ [BOSS name]  ████████████░░░░░░  P2        FIGHT 00:42      [style chip] │  <- top
    │                                                                          │
    │                        ( arena )                                         │
    │                                                                          │
    │ ┌ AI PANEL ───────────────────┐          ┌ PLAYER ────────────────────┐  │  <- bottom
    │ │ STYLE   AGGRESSIVE  0.82    │          │ ██████████████░░░░         │  │
    │ │ MODE    SHIELD   (0.82* ->) │          │ DODGE ▓▓▓▓▓░░  ATK ready   │  │
    │ │ d=142px  atk=1.7/s  idle=.2 │          │                            │  │
    │ │ POLICY  bandit_ucb  eps .15 │          │                            │  │
    │ │ ▸ blocked: thrash 3         │          │                            │  │
    │ └─────────────────────────────┘          └────────────────────────────┘  │
    └──────────────────────────────────────────────────────────────────────────┘

INFORMATION HIERARCHY (deliberate, so it does not become a dashboard)
    Tier 1 (always, large): boss HP, boss MODE chip, player HP, player style chip.
    Tier 2 (always, small): confidence, distance, attack rate, dodge cooldown.
    Tier 3 (debug key F1): full feature vector, policy internals, Q-values / bandit
            means, guard blocks, event ticker. Off by default — but never removed,
            because it is the thing you show the evaluator when they ask "is it real?".

  KEY PRINCIPLE: every AI number shown must be a number the code actually uses.
  No decorative meters. If it is on screen, it is inspectable.

THE STORY BEATS THE HUD MUST SELL
    * Style change   -> chip cross-fades + a one-line reason ("closed distance streak")
    * Mode change    -> chip pulses; boss outline changes colour AND silhouette
    * Exploration    -> chip shows "exploring" in dim text so a weird choice is explained
    * Punish window  -> HUD highlights it; the player learns the counterplay
    These four are what a viewer remembers. Budget time for them.

STATUS: STUB — layout agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass

from countershift.core.types import WorldSnapshot


@dataclass
class HudConfig:
    show_ai_panel: bool = True
    show_debug: bool = False          # F1
    show_damage_numbers: bool = True
    show_fps: bool = False
    scale: float = 1.0                # window scale vs. logical resolution


class Hud:
    """Draws all 2D overlay widgets from a WorldSnapshot + AI state.

    TODO(build) — widget list, each a small pure draw function:
        draw_boss_bar(surf, snap)      with phase ticks + enrage marker
        draw_player_bar(surf, snap)    with i-frame shimmer
        draw_style_chip(surf, est)     colour + label + confidence bar
        draw_mode_chip(surf, snap)     colour + silhouette glyph + dwell timer
        draw_ai_panel(surf, feats)     tier-2/3 rows
        draw_policy_panel(surf, state) Q-heatmap or bandit bars (F1)
        draw_event_ticker(surf, evs)   last 5 events, dim
        draw_timer(surf, t)
        draw_fight_end(surf, result)   outcome + a one-line explanation of what the
                                       boss learned ("SHIELD beat rushers 4:1")

    Rules:
        * Never mutate game state.
        * Every string goes through a cached text renderer (font rendering is slow).
        * All numbers formatted in one place (``fmt.py``) so units never disagree.
    """

    def __init__(self, cfg: HudConfig | None = None) -> None:
        self.cfg = cfg or HudConfig()

    def draw(self, surface, snap: WorldSnapshot, ai_state: dict) -> None:  # noqa: ANN001
        raise NotImplementedError("Hud.draw")
