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
    leaving room for learning while keeping the first fight readable.

The table and update rule are self-contained so they can be tested with scripted
styles before the live telemetry/classifier pipeline is available.
"""

from __future__ import annotations

import json
from pathlib import Path

from countershift.core.rng import Rng
from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot
from countershift.policy.base import IntervalReport, PolicyConfig, RewardSmoother
from countershift.policy.rule_policy import COUNTER_TABLE
from countershift.telemetry.features import FeatureVector

STYLE_BUCKETS: tuple[PlayerStyle, ...] = (
    PlayerStyle.AGGRESSIVE,
    PlayerStyle.DEFENSIVE,
    PlayerStyle.HIT_AND_RUN,
)
BRACKETS: tuple[int, ...] = (1, 2, 3)  # phase 1/2/3 (see Boss.phase)


class QTable:
    """The 3 x 3 x 4 table + its update rule. Deliberately a plain nested dict.

    Table operations:
        * ``q(style, bracket, mode) -> float`` with default 0.0
        * ``update(...)`` — one TD step, clipped
        * ``best(style, bracket, available) -> (mode, value)`` respecting cooldowns
        * ``to_json`` / ``from_json``; ``as_frame()`` for the report heatmap
        * ``seed_from_rules(rule_table, value=1.0)`` — warm start
    """

    def __init__(self) -> None:
        self.values: dict[tuple[PlayerStyle, int, BossMode], float] = {}

    def q(self, style: PlayerStyle, bracket: int, mode: BossMode) -> float:
        return float(self.values.get((style, bracket, mode), 0.0))

    def update(
        self,
        style: PlayerStyle,
        bracket: int,
        mode: BossMode,
        reward: float,
        next_style: PlayerStyle,
        next_bracket: int,
        alpha: float,
        gamma: float,
        terminal: bool = False,
        clip: float = 20.0,
        available: list[BossMode] | tuple[BossMode, ...] | None = None,
    ) -> None:
        current = self.q(style, bracket, mode)
        next_actions = (
            [action for action in BossMode if action != BossMode.REPOSITION]
            if available is None
            else list(available)
        )
        future = (
            0.0
            if terminal
            else max(
                (
                    self.q(next_style, next_bracket, action)
                    for action in next_actions
                    if action != BossMode.REPOSITION
                ),
                default=0.0,
            )
        )
        target = float(reward) + gamma * future
        updated = current + alpha * (target - current)
        self.values[(style, bracket, mode)] = max(-abs(clip), min(abs(clip), updated))

    def best(
        self, style: PlayerStyle, bracket: int, available: list[BossMode]
    ) -> tuple[BossMode, float]:
        choices = [m for m in available if m != BossMode.REPOSITION]
        if not choices:
            return BossMode.CHASE, self.q(style, bracket, BossMode.CHASE)
        mode = max(choices, key=lambda m: self.q(style, bracket, m))
        return mode, self.q(style, bracket, mode)

    def seed_from_rules(self, value: float = 1.0, measured: dict | None = None) -> None:
        for style in STYLE_BUCKETS:
            for bracket in BRACKETS:
                for mode in (BossMode.CHASE, BossMode.RANGED, BossMode.SHIELD, BossMode.SLAM):
                    prior = (measured or {}).get((style, mode))
                    self.values[(style, bracket, mode)] = float(
                        value if prior is None and mode == COUNTER_TABLE[style] else prior or 0.0
                    )

    def to_json(self) -> dict:
        return {f"{s.value}|{b}|{m.value}": value for (s, b, m), value in self.values.items()}

    @classmethod
    def from_json(cls, data: dict) -> QTable:
        table = cls()
        for key, value in data.items():
            style, bracket, mode = key.split("|", 2)
            table.values[(PlayerStyle(style), int(bracket), BossMode(mode))] = float(value)
        return table

    def as_frame(self):
        import pandas as pd

        return pd.DataFrame(
            [
                {"style": s.value, "phase": b, "mode": m.value, "q": self.q(s, b, m)}
                for s in STYLE_BUCKETS
                for b in BRACKETS
                for m in (BossMode.CHASE, BossMode.RANGED, BossMode.SHIELD, BossMode.SLAM)
            ]
        )


class QLearningPolicy:
    """Epsilon-greedy tabular Q-learning over (style, hp bracket)."""

    name = "q_learning"

    def __init__(
        self,
        cfg: PolicyConfig | None = None,
        *,
        alpha: float = 0.25,
        gamma: float = 0.90,
        eps0: float = 0.30,
        eps_min: float = 0.05,
        eps_decay: float = 0.85,
        prior: str = "rule_table",
        prior_strength: float | None = None,
    ) -> None:
        self.cfg = cfg or PolicyConfig()
        self.table = QTable()
        self.alpha, self.gamma = alpha, gamma
        self.eps0, self.eps_min, self.eps_decay = eps0, eps_min, eps_decay
        self.prior = prior
        self.prior_strength = float(
            cfg.prior_strength if prior_strength is None else prior_strength
        )
        self.epsilon = eps0
        self.fight_index = 0
        self.rng = Rng(0, "policy/q_learning")
        self._last_decision_t = float("-inf")
        self._explorations = 0
        self._decisions = 0
        self._last_state: tuple[PlayerStyle, int, BossMode] | None = None
        self._proposed_state: tuple[PlayerStyle, int, BossMode] | None = None
        self._reward_smoother = RewardSmoother()
        self._explore_cooldown = 0.0

    def reset(self, fight_seed: int) -> None:
        """Per-fight reset: keep Q values, recompute epsilon for this fight number."""
        self.fight_index += 1
        self.epsilon = max(
            self.eps_min, self.eps0 * (self.eps_decay ** max(0, self.fight_index - 1))
        )
        self.rng = Rng(fight_seed, "policy/q_learning")
        self._last_decision_t = float("-inf")
        self._explorations = 0
        self._decisions = 0
        self._last_state = None
        self._proposed_state = None
        self._reward_smoother.reset()
        self._explore_cooldown = 0.0
        if not self.table.values and self.prior != "none":
            self.table.seed_from_rules(
                self.prior_strength,
                {},
            )

    def decide(
        self,
        world: WorldSnapshot,
        features: FeatureVector,
        style: PlayerStyle,
        now: float,
        available: list[BossMode] | None = None,
    ) -> Decision | None:
        if now - self._last_decision_t < self.cfg.decision_interval:
            return None
        self._last_decision_t = now
        available = [
            m
            for m in (list(BossMode) if available is None else available)
            if m != BossMode.REPOSITION
        ]
        if not available:
            return None
        # UNKNOWN is a deliberate cold-start state. It follows the safe rule-table
        # default and must never create or update a learned state.
        if style == PlayerStyle.UNKNOWN:
            self._last_state = None
            self._proposed_state = None
            if world.boss.mode == BossMode.CHASE:
                return None
            if BossMode.CHASE not in available:
                return None
            target = BossMode.CHASE
            return Decision(target, 1.0, f"q: unknown -> {target.value}", style, self.name)
        effective_style = style
        bracket = self._bracket(world)
        explore = self._explore_cooldown <= 0.0 and self.rng.chance(self.epsilon)
        if (
            explore
            and self._explorations + 1
            <= self.cfg.explore_cap_per_fight * (self._decisions + 1) + 1e-9
        ):
            best_value = max(
                self.table.q(effective_style, bracket, candidate) for candidate in available
            )
            candidates = [
                candidate
                for candidate in available
                if self.table.q(effective_style, bracket, candidate)
                >= best_value - self.cfg.explore_floor
            ]
            mode = self.rng.choice(candidates)
        else:
            explore = False
            mode, _ = self.table.best(effective_style, bracket, available)
        if (
            mode != world.boss.mode
            and world.boss.mode != BossMode.REPOSITION
            and world.boss.mode_elapsed < max(1.5, self.cfg.decision_interval * 1.5)
        ):
            return None
        self._decisions += 1
        self._explore_cooldown = max(0.0, self._explore_cooldown - self.cfg.decision_interval)
        if explore:
            self._explorations += 1
        self._proposed_state = (effective_style, bracket, mode)
        return Decision(
            mode,
            1.0,
            f"{'explore' if explore else 'q'}: {mode.value}",
            style,
            self.name,
            exploratory=explore,
        )

    def decision_feedback(self, decision: Decision, accepted: bool) -> None:
        if accepted and self._proposed_state is not None:
            self._last_state = self._proposed_state
        elif not accepted:
            self._proposed_state = None

    def observe(self, report: IntervalReport) -> None:
        """One TD update from the interval that just ended."""
        if self._last_state is None:
            return
        style, bracket, mode = self._last_state
        if report.player_style_guess == PlayerStyle.UNKNOWN:
            return
        next_style = report.next_style if report.next_style in STYLE_BUCKETS else style
        reward = self._reward_smoother.update(report, self.cfg.weights)
        self.table.update(
            style,
            bracket,
            mode,
            reward,
            next_style,
            report.next_phase,
            self.alpha,
            self.gamma,
            terminal=report.terminal,
            clip=self.cfg.clip,
            available=report.available_actions,
        )
        if reward > 0.2:
            self._explore_cooldown = 10.0
        if report.terminal or report.chosen_mode != mode:
            self._last_state = None

    def value_for(self, style, mode, world=None):
        bracket = self._bracket(world) if world is not None else 1
        return self.table.q(style, bracket, mode)

    def snapshot_state(self) -> dict:
        return {
            "epsilon": self.epsilon,
            "fight_index": self.fight_index,
            "table": self.table.to_json(),
            "explorations": self._explorations,
            "decisions": self._decisions,
        }

    def save(self, path: str) -> None:
        from countershift.telemetry.features import FEATURE_SCHEMA_VERSION

        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(
                {
                    "schema": FEATURE_SCHEMA_VERSION,
                    "feature_schema": FEATURE_SCHEMA_VERSION,
                    "policy_kind": "q_learning",
                    **self.snapshot_state(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def load(self, path: str) -> None:
        import warnings

        from countershift.telemetry.features import FEATURE_SCHEMA_VERSION

        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("schema") != FEATURE_SCHEMA_VERSION:
            warnings.warn(
                "Q-table artifact feature schema mismatch; starting fresh",
                RuntimeWarning,
                stacklevel=2,
            )
            self.table = QTable()
            self.fight_index = 0
            self.epsilon = self.eps0
            return
        self.table = QTable.from_json(data.get("table", {}))
        self.epsilon = float(data.get("epsilon", self.eps0))
        self.fight_index = int(data.get("fight_index", 0))

    @staticmethod
    def _bracket(world: WorldSnapshot) -> int:
        fraction = world.boss.hp / max(world.boss.max_hp, 1e-9)
        return 1 if fraction > 2 / 3 else 2 if fraction > 1 / 3 else 3
