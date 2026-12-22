"""The adaptation layer's interface: state in -> boss mode out, plus reward feedback.

WHY THIS EXISTS
    Three interchangeable brains (static, rule table, Q-learning) must be swappable at
    the press of a config flag and must produce the *same* kind of output so the boss,
    HUD, logging and evaluation never branch on which one is running. That is this file.

    It also defines the reward, which is the most important design decision in the
    whole learning half of the project and deserves to be written down in one place.

REWARD DEFINITION (v1)
    On every decision interval (1 s), for the interval that just elapsed:

        r = + w_hit * damage_dealt_to_player
            - w_taken * damage_taken_from_player
            - w_style_miss * (did the chosen mode fail to pressure the detected style?)
            - w_switch * (did we switch modes for no reason?)
            + w_win * 1 if fight won

    Defaults: w_hit=1.0, w_taken=1.0, w_style_miss=0.5, w_switch=0.2, w_win=10.

    WHY NOT JUST "damage differential": because the boss can farm a camper by chipping
    them slowly and never winning. The switch penalty keeps the fight *readable*
    (twitchy mode-flipping looks random and is unpleasant), and the win bonus aligns
    the reward with the actual objective. Justify this in the report; it is a real
    design choice, not a detail.

DECISION INTERVAL
    The proposal says 1-2 s. Use 1.0 s for adaptive policies, but never switch inside
    a committed attack (see Boss.can_switch). The policy is *asked* every frame and
    only answers at its own cadence — same cadence for every policy, for fair comparison.

EXPLORATION BUDGET
    Exploration is capped per fight (e.g. <= 25% of decisions) so a demo fight never
    devolves into the boss randomly flailing. When the cap is hit, behave greedily.

"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Protocol

from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot
from countershift.telemetry.features import FeatureVector


@dataclass(slots=True)
class IntervalReport:
    """What happened during the last decision interval — the reward's raw material."""

    damage_dealt: float = 0.0  # boss -> player
    damage_taken: float = 0.0  # player -> boss
    player_style_guess: PlayerStyle = PlayerStyle.UNKNOWN
    chosen_mode: BossMode = BossMode.REPOSITION
    switches: int = 0
    duration: float = 1.0
    fight_won: bool = False
    boss_phase: int = 1
    next_style: PlayerStyle = PlayerStyle.UNKNOWN
    next_phase: int = 1
    terminal: bool = False
    style_changed: bool = False
    accepted_action: BossMode | None = None
    available_actions: tuple[BossMode, ...] = ()
    player_max_hp: float = 1.0
    boss_max_hp: float = 1.0

    def reward(self, weights: dict[str, float] | None = None) -> float:
        """Compute r per the definition above.

        ``damage_dealt`` is damage inflicted by the boss. ``damage_taken`` is
        damage inflicted on the boss, matching the names in ``FightResult``.
        """
        weights = weights or {}
        kind = str(weights.get("kind", "legacy"))
        hit = float(weights.get("hit", 1.0))
        taken = float(weights.get("taken", 1.0))
        scale = float(weights.get("scale", 20.0))
        style_miss_weight = float(weights.get("style_miss", 0.0))
        switch_weight = float(weights.get("switch", 0.05))
        win_weight = float(weights.get("win", 10.0))
        timeout_weight = float(weights.get("timeout", -5.0))
        no_progress_weight = float(weights.get("no_progress", 0.0))
        damage_mode = self.chosen_mode in {
            BossMode.CHASE,
            BossMode.RANGED,
            BossMode.SHIELD,
            BossMode.SLAM,
        }
        style_miss = damage_mode and self.damage_dealt <= 0.0 and self.damage_taken > 0.0
        switch_penalty = self.switches if not self.style_changed else 0
        if kind == "advantage":
            dealt = self.damage_dealt / max(float(self.player_max_hp), 1e-9)
            received = self.damage_taken / max(float(self.boss_max_hp), 1e-9)
        else:
            dealt, received = self.damage_dealt, self.damage_taken
        reward = (
            scale * (hit * dealt - taken * received)
            - style_miss_weight * float(style_miss)
            - switch_weight * switch_penalty
            + (win_weight if self.fight_won else 0.0)
        )
        if self.terminal and not self.fight_won:
            reward += timeout_weight
        if not self.terminal and self.damage_dealt <= 0.0 and self.damage_taken <= 1e-9:
            reward += no_progress_weight
        clip = float(weights.get("clip", 20.0))
        return max(-abs(clip), min(abs(clip), float(reward)))


class RewardSmoother:
    """Three-interval EMA used by both learners; sparse volleys remain visible."""

    def __init__(self, span: int = 3) -> None:
        self.values = deque(maxlen=span)

    def reset(self) -> None:
        self.values.clear()

    def update(self, report: IntervalReport, weights: dict[str, float]) -> float:
        value = report.reward(weights)
        self.values.append(value)
        # A short arithmetic EMA is deterministic and has no warm-up bias.
        alpha = 2.0 / (len(self.values) + 1.0)
        result = 0.0
        for item in self.values:
            result = alpha * item + (1.0 - alpha) * result
        return result


@dataclass
class PolicyConfig:
    """Shared knobs; specialised fields live in each policy's own config section."""

    decision_interval: float = 1.0
    explore_cap_per_fight: float = 0.25
    min_style_hold: float = 0.8
    enrage_hp_frac: float = 0.30
    clip: float = 20.0
    weights: dict[str, float] = field(
        default_factory=lambda: {
            "hit": 1.0,
            "taken": 1.0,
            "style_miss": 0.0,
            "switch": 0.05,
            "win": 10.0,
            "scale": 20.0,
            "no_progress": 0.0,
        }
    )
    counter_table: dict[str, str] = field(default_factory=dict)
    reward_kind: str = "advantage"
    prior_strength: float = 5.0
    hold_margin: float = 0.05
    max_hold: float = 20.0
    explore_floor: float = 0.30
    min_new_style_seconds: float = 3.0
    aggressive_follow_up: str = "slam"

    @classmethod
    def from_config(cls, cfg) -> PolicyConfig:
        """Build policy settings from a full or policy-section Config."""
        get = cfg.get
        return cls(
            decision_interval=float(get("policy.decision_interval", get("decision_interval", 1.0))),
            explore_cap_per_fight=float(
                get("policy.explore_cap_per_fight", get("explore_cap_per_fight", 0.25))
            ),
            min_style_hold=float(get("policy.min_style_hold", get("min_style_hold", 0.8))),
            enrage_hp_frac=float(get("boss.general.enrage_hp_frac", get("enrage_hp_frac", 0.30))),
            clip=float(
                get("policy.reward.clip", get("reward.clip", [-20.0, 20.0]))[1]
                if isinstance(get("policy.reward.clip", get("reward.clip", 20.0)), list)
                else get("policy.reward.clip", get("reward.clip", 20.0))
            ),
            weights={
                "kind": str(get("policy.reward.kind", "advantage")),
                "hit": float(get("policy.reward.hit", get("reward.hit", 1.0))),
                "taken": float(get("policy.reward.taken", get("reward.taken", 1.0))),
                "style_miss": float(get("policy.reward.style_miss", get("reward.style_miss", 0.0))),
                "switch": float(get("policy.reward.switch", get("reward.switch", 0.05))),
                "win": float(get("policy.reward.win", get("reward.win", 10.0))),
                "scale": float(get("policy.reward.scale", get("reward.scale", 20.0))),
                "timeout": float(get("policy.reward.timeout", get("reward.timeout", -5.0))),
                "no_progress": float(
                    get("policy.reward.no_progress", get("reward.no_progress", 0.0))
                ),
            },
            counter_table=dict(get("policy.rule.counter_table", {}) or {}),
            reward_kind=str(get("policy.reward.kind", "advantage")),
            prior_strength=float(
                get("policy.qlearning.prior_strength", 1.0)
            ),
            hold_margin=float(get("policy.hold_margin", 0.05)),
            max_hold=float(get("policy.max_hold", 20.0)),
            explore_floor=float(get("policy.explore_floor", 0.30)),
            min_new_style_seconds=float(get("policy.rule.min_new_style_seconds", 3.0)),
            aggressive_follow_up=str(get("policy.rule.aggressive_follow_up", "slam") or ""),
        )


class Policy(Protocol):
    """All bosses' brains look like this."""

    name: str

    def reset(self, fight_seed: int) -> None:
        """Called at fight start. Cross-fight memory (persisted tables) survives here."""
        ...

    def decide(
        self,
        world: WorldSnapshot,
        features: FeatureVector,
        style: PlayerStyle,
        now: float,
        available: list[BossMode] | None = None,
    ) -> Decision | None:
        """Return a Decision when the interval has elapsed, else None.

        Returning None means "keep the current mode" — the cheap, common path.
        """
        ...

    def observe(self, report: IntervalReport) -> None:
        """Feedback for the interval that just ended (learning happens here)."""
        ...

    def snapshot_state(self) -> dict:
        """Serialisable view of learned tables/weights (logged every fight)."""
        ...
