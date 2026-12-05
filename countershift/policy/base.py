"""The adaptation layer's interface: state in -> boss mode out, plus reward feedback.

WHY THIS EXISTS
    Three interchangeable brains (rule table, bandit, Q-learning) must be swappable at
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

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot
from countershift.telemetry.features import FeatureVector


@dataclass(slots=True)
class IntervalReport:
    """What happened during the last decision interval — the reward's raw material."""

    damage_dealt: float = 0.0     # boss -> player
    damage_taken: float = 0.0     # player -> boss
    player_style_guess: PlayerStyle = PlayerStyle.UNKNOWN
    chosen_mode: BossMode = BossMode.REPOSITION
    switches: int = 0
    duration: float = 1.0

    def reward(self, weights: dict[str, float] | None = None) -> float:
        """Compute r per the definition above.

        TODO(build): apply weights, clamp to a sane range, return float.
        """
        raise NotImplementedError("IntervalReport.reward")


@dataclass
class PolicyConfig:
    """Shared knobs; specialised fields live in each policy's own config section."""

    decision_interval: float = 1.0
    explore_cap_per_fight: float = 0.25
    min_style_hold: float = 0.8
    weights: dict[str, float] = field(default_factory=lambda: {
        "hit": 1.0, "taken": 1.0, "style_miss": 0.5, "switch": 0.2, "win": 10.0,
    })


class Policy(Protocol):
    """All bosses' brains look like this."""

    name: str

    def reset(self, fight_seed: int) -> None:
        """Called at fight start. Cross-fight memory (persisted tables) survives here."""
        ...

    def decide(self, world: WorldSnapshot, features: FeatureVector,
               style: PlayerStyle, now: float) -> Decision | None:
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
