"""Fairness + readability guards wrapped around any Policy.

WHY THIS EXISTS
    This is the file that decides whether the boss feels *adaptive* or *cheating*.
    Three failure modes will absolutely happen if unguarded, and each one kills the
    demo:

    1. THRASHING. The classifier flips AGG/DEF for two consecutive windows and the boss
       changes stance every half second. Reads as a bug. Fix: minimum dwell, and the
       policy layer ignores styles younger than ``min_style_hold``.

    2. UNFAIR READS. The boss switches to SLAM exactly as the player commits to an
       attack, with no telegraph. Reads as cheating. Fix: mode changes may not cancel a
       live telegraph, and a switch into a *damaging* mode always costs a wind-up.

    3. LOSING TO A GOOD PLAYER VIA RNG. Because the reward is "damage dealt", a policy
       can drift into spammy behaviour. Fix: an entropy/novelty floor and a hard cap on
       consecutive repeats of the same damage mode, so the boss stays legible.

    None of these make the boss weaker — they make it *clearly* adaptive rather than
    random. They are also easy to demo: log "blocked by guard" counts and show that a
    naive policy thrash-switches 4x more often.

STATUS: STUB — rules agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass

from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot


@dataclass
class GuardConfig:
    min_dwell_seconds: float = 0.9         # a mode must live this long
    min_style_hold_seconds: float = 0.8    # don't act on a brand-new style label
    max_same_mode_streak: int = 3          # then force a different, available mode
    forbid_switch_during_telegraph: bool = True
    damage_mode_windup_required: bool = True
    exploration_cap_per_fight: float = 0.25


class PolicyGuard:
    """Sanitises a Decision before the boss acts on it.

    TODO(build):
        * ``check(world, decision, style_hold_time) -> tuple[Decision | None, str]``
          returns (accepted-or-amended decision, reason-if-blocked)
        * rule order: telegraph lock -> dwell -> style hold -> streak -> availability
        * on block, count it and (optionally) ask the policy for its 2nd choice;
          do NOT silently fall back to the rule table, that hides the bug
        * counters feed ``GuardStats`` -> logged + shown in the debug HUD
    """

    def __init__(self, cfg: GuardConfig | None = None) -> None:
        self.cfg = cfg or GuardConfig()

    def check(self, world: WorldSnapshot, decision: Decision,
              style_hold_time: float) -> tuple[Decision | None, str]:
        raise NotImplementedError("PolicyGuard.check")

    def stats(self) -> dict[str, int]:
        raise NotImplementedError


class PolicyFactory:
    """Builds a Policy from config. The single switch the rest of the game uses.

    TODO(build):
        kinds: "static_chase" | "static_ranged" | "static_shield" | "static_slam"
               "rule_based" | "bandit_ucb" | "bandit_eps" | "q_learning"
        ``static_*`` = the control condition (never adapts) — required for the report's
        static-vs-adaptive comparison, so they must exist as first-class policies.
    """

    @staticmethod
    def build(kind: str, cfg=None, *, seed: int = 0):  # noqa: ANN001
        raise NotImplementedError("PolicyFactory.build")
