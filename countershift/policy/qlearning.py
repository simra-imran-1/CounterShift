"""Tabular Q-learning adaptation: the proposal's headline technique.

WHY THIS EXISTS
    The proposal specifies: state = player style x boss health bracket, action = boss
    mode, reward = damage dealt - damage taken. That table is tiny (3 x 3 x 4 = 36
    entries) which is exactly why it can learn inside a single fight — and why it is
    the right scope for a semester project. This file owns that table and nothing else.

STATE DISCRETISATION
    s = (style, bracket) where
        style   in {aggressive, defensive, hit_and_run}   (UNKNOWN folded into a
                  "cold" bucket that behaves like the rule table; never learned into
                  the main table, so warm-up data cannot poison it)
        bracket in {P1: 66-100%, P2: 33-66%, P3: 0-33%} of boss HP

    Why bracket HP? Because what works at full HP (pressure) differs from what works
    at 15% (closing out the kill - the boss should stop kiting and finish). The bracket
    also gives the learner a way to *change behaviour as the fight progresses*, which is
    immediately visible in the demo and reads as "the boss is thinking".

UPDATE RULE
    Q(s,a) <- Q(s,a) + alpha * [ r + gamma * max_a' Q(s',a') - Q(s,a) ]

    alpha (learning rate) 0.25 — high, because we get ~60-90 updates per fight
    gamma (discount)      0.90 — the fight is finite; no need for near-1 discounting
    Rewards are clipped to [-20, +20] so a freak interval cannot blow up a cell.

OFF-POLICY CORRECTNESS CAVEAT (report this)
    The next state s' is determined by the *player's* style and the boss's HP, both of
    which continue to evolve while we act. This is a genuine MDP only if we treat the
    player as part of the environment (it is — from the boss's point of view). Say so
    explicitly in the report: this is *opponent-as-environment* RL, not self-play.

EXPLORATION
    epsilon-greedy with epsilon decaying per fight: eps = max(eps_min, eps0 * 0.85^fight).
    Cap the number of exploratory decisions per fight. Log the eps used.

WARM START
    Q-table can be pre-seeded from the rule table (each rule's mode gets a small
    positive value). This guarantees the first fight is not gibberish while still
    leaving room for learning. Same philosophical choice as the bandit prior.

STATUS: STUB — formulation agreed, bodies pending.
"""

from __future__ import annotations

from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot
from countershift.policy.base import IntervalReport, PolicyConfig
from countershift.telemetry.features import FeatureVector

STYLE_BUCKETS: tuple[PlayerStyle, ...] = (
    PlayerStyle.AGGRESSIVE, PlayerStyle.DEFENSIVE, PlayerStyle.HIT_AND_RUN,
)
BRACKETS: tuple[int, ...] = (1, 2, 3)          # phase 1/2/3 (see Boss.phase)


class QTable:
    """The 3 x 3 x 4 table + its update rule. Deliberately a plain nested dict.

    TODO(build):
        * ``q(style, bracket, mode) -> float`` with default 0.0
        * ``update(...)`` — one TD step, clipped
        * ``best(style, bracket, available) -> (mode, value)`` respecting cooldowns
        * ``to_json`` / ``from_json``; ``as_frame()`` for the report heatmap
        * ``seed_from_rules(rule_table, value=1.0)`` — warm start
    """

    def q(self, style: PlayerStyle, bracket: int, mode: BossMode) -> float:
        raise NotImplementedError

    def update(self, style: PlayerStyle, bracket: int, mode: BossMode, reward: float,
               next_style: PlayerStyle, next_bracket: int, alpha: float, gamma: float) -> None:
        raise NotImplementedError

    def best(self, style: PlayerStyle, bracket: int,
             available: list[BossMode]) -> tuple[BossMode, float]:
        raise NotImplementedError


class QLearningPolicy:
    """Epsilon-greedy tabular Q-learning over (style, hp bracket)."""

    name = "q_learning"

    def __init__(self, cfg: PolicyConfig | None = None, *, alpha: float = 0.25,
                 gamma: float = 0.90, eps0: float = 0.30, eps_min: float = 0.05,
                 eps_decay: float = 0.85) -> None:
        self.cfg = cfg or PolicyConfig()
        self.table = QTable()
        self.alpha, self.gamma = alpha, gamma
        self.eps0, self.eps_min, self.eps_decay = eps0, eps_min, eps_decay

    def reset(self, fight_seed: int) -> None:
        """Per-fight reset: keep Q values, recompute epsilon for this fight number."""
        raise NotImplementedError

    def decide(self, world: WorldSnapshot, features: FeatureVector,
               style: PlayerStyle, now: float) -> Decision | None:
        raise NotImplementedError("QLearningPolicy.decide")

    def observe(self, report: IntervalReport) -> None:
        """One TD update from the interval that just ended."""
        raise NotImplementedError

    def snapshot_state(self) -> dict:
        raise NotImplementedError

    def save(self, path: str) -> None:
        raise NotImplementedError

    def load(self, path: str) -> None:
        raise NotImplementedError
