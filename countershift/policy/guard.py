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
    min_dwell_seconds: float = 0.9  # a mode must live this long
    min_style_hold_seconds: float = 0.8  # don't act on a brand-new style label
    max_same_mode_streak: int = 3  # then force a different, available mode
    forbid_switch_during_telegraph: bool = True
    damage_mode_windup_required: bool = True
    exploration_cap_per_fight: float = 0.25
    max_switches_per_10s: int = 4
    max_mode_time_frac_shield: float = 0.35

    @classmethod
    def from_config(cls, cfg) -> GuardConfig:
        get = cfg.get
        return cls(
            min_dwell_seconds=float(
                get("policy.guard.min_dwell_seconds", get("general.mode_min_dwell", 0.9))
            ),
            min_style_hold_seconds=float(
                get("policy.guard.min_style_hold_seconds", get("policy.min_style_hold", 0.8))
            ),
            max_same_mode_streak=int(get("policy.guard.max_same_mode_streak", 3)),
            forbid_switch_during_telegraph=bool(
                get("policy.guard.forbid_switch_during_telegraph", True)
            ),
            damage_mode_windup_required=bool(get("policy.guard.damage_mode_windup_required", True)),
            exploration_cap_per_fight=float(get("policy.explore_cap_per_fight", 0.25)),
            max_switches_per_10s=int(get("policy.guard.max_switches_per_10s", 4)),
            max_mode_time_frac_shield=float(get("policy.guard.max_mode_time_frac.shield", 0.35)),
        )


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
        self._counts: dict[str, int] = {}
        self._explorations = 0
        self._decisions = 0
        self._last_mode: BossMode | None = None
        self._same_streak = 0
        self._switch_times: list[float] = []
        self._shield_seconds = 0.0
        self._last_check_t: float | None = None

    def reset(self) -> None:
        self._counts.clear()
        self._explorations = 0
        self._decisions = 0
        self._last_mode = None
        self._same_streak = 0
        self._switch_times.clear()
        self._shield_seconds = 0.0
        self._last_check_t = None

    def check(
        self,
        world: WorldSnapshot,
        decision: Decision,
        style_hold_time: float,
        available: list[BossMode] | None = None,
    ) -> tuple[Decision | None, str]:
        if decision.mode == world.boss.mode:
            return None, "noop"
        available = list(BossMode) if available is None else list(available)

        if self._last_check_t is not None and world.boss.mode == BossMode.SHIELD:
            self._shield_seconds += max(0.0, world.t - self._last_check_t)
        self._last_check_t = world.t

        def block(reason: str) -> tuple[Decision | None, str]:
            self._counts[reason] = self._counts.get(reason, 0) + 1
            return None, reason

        if self.cfg.forbid_switch_during_telegraph and world.boss.telegraph_active:
            return block("telegraph")
        if world.boss.mode_elapsed < self.cfg.min_dwell_seconds:
            return block("dwell")
        self._switch_times = [t for t in self._switch_times if world.t - t <= 10.0]
        if len(self._switch_times) >= self.cfg.max_switches_per_10s:
            return block("switch_rate")
        if (
            decision.player_style != PlayerStyle.UNKNOWN
            and style_hold_time < self.cfg.min_style_hold_seconds
        ):
            return block("style_hold")
        if (
            self.cfg.damage_mode_windup_required
            and decision.mode in {BossMode.CHASE, BossMode.RANGED, BossMode.SHIELD, BossMode.SLAM}
            and not decision.requires_windup
        ):
            return block("windup_required")
        if (
            decision.mode == BossMode.SHIELD
            and world.t > 0
            and self._shield_seconds / world.t >= self.cfg.max_mode_time_frac_shield
        ):
            return block("shield_time_cap")
        damage_modes = {BossMode.CHASE, BossMode.RANGED, BossMode.SHIELD, BossMode.SLAM}
        prospective_streak = self._same_streak + 1 if self._last_mode == decision.mode else 1
        if decision.mode in damage_modes and prospective_streak > self.cfg.max_same_mode_streak:
            alternate = next(
                (m for m in available if m in damage_modes and m != decision.mode), None
            )
            if alternate is None:
                return block("streak")
            decision = Decision(
                alternate,
                decision.confidence,
                decision.reason + " (guard: streak)",
                decision.player_style,
                decision.policy_name,
                decision.exploratory,
            )
            self._counts["streak"] = self._counts.get("streak", 0) + 1
            prospective_streak = self._same_streak + 1 if self._last_mode == alternate else 1
        if decision.mode not in available:
            return block("unavailable")
        if decision.exploratory:
            cap = self.cfg.exploration_cap_per_fight * (self._decisions + 1)
            if self._explorations + 1 > cap + 1e-9:
                return block("explore_cap")
        self._decisions += 1
        if decision.exploratory:
            self._explorations += 1
        self._same_streak = prospective_streak if decision.mode in damage_modes else 0
        if decision.mode in damage_modes:
            decision = Decision(
                decision.mode,
                decision.confidence,
                decision.reason,
                decision.player_style,
                decision.policy_name,
                decision.exploratory,
                self.cfg.damage_mode_windup_required,
            )
        self._last_mode = decision.mode
        self._switch_times.append(world.t)
        self._counts["accepted"] = self._counts.get("accepted", 0) + 1
        return decision, "accepted"

    def stats(self) -> dict[str, int | float]:
        stats: dict[str, int | float] = dict(self._counts)
        stats["decisions"] = self._decisions
        stats["explorations"] = self._explorations
        stats["explore_rate"] = self._explorations / self._decisions if self._decisions else 0.0
        return stats


class PolicyFactory:
    """Builds a Policy from config. The single switch the rest of the game uses.

    TODO(build):
        kinds: "static_chase" | "static_ranged" | "static_shield" | "static_slam"
               "rule_based" | "bandit_ucb" | "bandit_eps" | "q_learning"
        ``static_*`` = the control condition (never adapts) — required for the report's
        static-vs-adaptive comparison, so they must exist as first-class policies.
    """

    @staticmethod
    def build(kind: str, cfg=None, *, seed: int = 0):
        from countershift.policy.base import PolicyConfig
        from countershift.policy.rule_policy import RulePolicy
        from countershift.policy.static_policy import StaticPolicy

        policy_cfg = (
            cfg
            if isinstance(cfg, PolicyConfig)
            else PolicyConfig.from_config(cfg)
            if cfg
            else PolicyConfig()
        )
        static_modes = {
            "static_chase": BossMode.CHASE,
            "static_ranged": BossMode.RANGED,
            "static_shield": BossMode.SHIELD,
            "static_slam": BossMode.SLAM,
        }
        if kind in static_modes:
            return StaticPolicy(static_modes[kind], policy_cfg)
        if kind == "rule_based":
            return RulePolicy(policy_cfg)
        if kind in {"bandit_ucb", "bandit_eps"}:
            from countershift.policy.bandit_policy import BanditPolicy

            algorithm = "epsilon_greedy" if kind == "bandit_eps" else "ucb1"
            c = float(cfg.get("policy.bandit.c", 1.2)) if cfg is not None else 1.2
            epsilon = float(cfg.get("policy.bandit.epsilon", 0.15)) if cfg is not None else 0.15
            prior = (
                str(cfg.get("policy.bandit.prior", "rule_table"))
                if cfg is not None
                else "rule_table"
            )
            return BanditPolicy(policy_cfg, algorithm=algorithm, c=c, epsilon=epsilon, prior=prior)
        if kind == "q_learning":
            from countershift.policy.qlearning import QLearningPolicy

            if cfg is None:
                return QLearningPolicy(policy_cfg)
            return QLearningPolicy(
                policy_cfg,
                alpha=float(cfg.get("policy.qlearning.alpha", 0.25)),
                gamma=float(cfg.get("policy.qlearning.gamma", 0.90)),
                eps0=float(cfg.get("policy.qlearning.epsilon_start", 0.30)),
                eps_min=float(cfg.get("policy.qlearning.epsilon_min", 0.05)),
                eps_decay=float(cfg.get("policy.qlearning.epsilon_decay", 0.85)),
            )
        valid = sorted((*static_modes, "rule_based", "bandit_ucb", "bandit_eps", "q_learning"))
        raise ValueError(f"unknown policy {kind!r}; valid kinds: {', '.join(valid)}")
