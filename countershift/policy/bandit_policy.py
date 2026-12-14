"""Multi-armed bandit adaptation: learn which mode pays off per player style.

WHY THIS EXISTS
    The proposal's middle rung between "rules" and "Q-learning". A bandit is the right
    tool for this problem's *statistical* shape: we get one reward per decision, the
    action only affects reward through the fight (no clean full MDP needed), and we
    need fast learning inside a single 60-90 s fight. Fewer moving parts than RL means
    it can also learn *across* fights from a persisted table, which is the demo we want
    ("watch it get better over 20 fights").

FORMULATION
    For each detected style s there is its own bandit with |BossMode| arms.
    Choice: UCB1 default, epsilon-greedy available.
        UCB1:  pick argmax_a  Q(s,a) + c * sqrt( ln N(s) / N(s,a) )
        eps-greedy: with prob eps pick random arm, else argmax Q(s,a)
    Reward comes from ``IntervalReport.reward()`` — the SAME function the Q-learner uses.

    WHY epsilon-GREEDY IS THE DEFAULT *LOOK*, UCB1 IS THE DEFAULT *ALGORITHM*:
    epsilon-greedy gives you a clean "exploration moment" to show on screen; UCB1 is
    more sample-efficient. Implement both, pick by config, report the comparison.

COLD START (important, easy to get wrong)
    Initialize each arm with a prior so the boss does not open the fight by doing
    something stupid. Default prior = one phantom pull per arm with the reward of
    "the rule table's choice" -> the bandit starts at rule-table behaviour and
    improves from there. This makes the demo good from second one and makes the
    comparison against the rule baseline fair (same start, learning only).

CROSS-FIGHT LEARNING
    Tables persist to ``models/bandit_<version>.json`` keyed by (style, mode) with
    counts and means. A run can start "fresh" (no file), "warm" (loaded, read-only
    for the demo of learning-within-a-fight), or "training". Always log which.

CONFOUND TO GUARD AGAINST
    Rewards depend on how the *player* reacts, and against a bot the player is fixed —
    so a table learned vs. the rusher bot can be actively bad vs. a human. Mitigation:
    train on a mixture of archetypes with jitter and validate on held-out archetypes.

The table and policy are self-contained so they can be tested with scripted styles
before the live telemetry/classifier pipeline is available.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from countershift.core.rng import Rng
from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot
from countershift.policy.base import IntervalReport, PolicyConfig
from countershift.policy.rule_policy import COUNTER_TABLE
from countershift.telemetry.features import FeatureVector


class BanditTable:
    """Counts + mean rewards per (style, mode). Small, JSON-friendly, inspectable.

    TODO(build):
        * ``update(style, mode, reward)`` -> incremental mean
        * ``q(style, mode)``, ``n(style, mode)``, ``n_total(style)``
        * ``to_json`` / ``from_json``
        * ``as_frame()`` -> tidy DataFrame for the report heatmap figure
    """

    def __init__(self) -> None:
        self.counts: dict[tuple[PlayerStyle, BossMode], int] = {}
        self.means: dict[tuple[PlayerStyle, BossMode], float] = {}

    def q(self, style: PlayerStyle, mode: BossMode) -> float:
        return float(self.means.get((style, mode), 0.0))

    def n(self, style: PlayerStyle, mode: BossMode) -> int:
        return int(self.counts.get((style, mode), 0))

    def n_total(self, style: PlayerStyle) -> int:
        return sum(self.n(style, mode) for mode in BossMode if mode != BossMode.REPOSITION)

    def update(self, style: PlayerStyle, mode: BossMode, reward: float) -> None:
        key = (style, mode)
        count = self.counts.get(key, 0) + 1
        old = self.means.get(key, 0.0)
        self.counts[key] = count
        self.means[key] = old + (float(reward) - old) / count

    def to_json(self) -> dict:
        return {
            "counts": {f"{s.value}|{m.value}": n for (s, m), n in self.counts.items()},
            "means": {f"{s.value}|{m.value}": q for (s, m), q in self.means.items()},
        }

    @classmethod
    def from_json(cls, data: dict) -> BanditTable:
        table = cls()
        for key, value in data.get("counts", {}).items():
            style, mode = key.split("|", 1)
            table.counts[(PlayerStyle(style), BossMode(mode))] = int(value)
        for key, value in data.get("means", {}).items():
            style, mode = key.split("|", 1)
            table.means[(PlayerStyle(style), BossMode(mode))] = float(value)
        return table

    def as_frame(self):
        import pandas as pd

        rows = []
        for style in PlayerStyle:
            for mode in BossMode:
                rows.append(
                    {
                        "style": style.value,
                        "mode": mode.value,
                        "count": self.n(style, mode),
                        "mean": self.q(style, mode),
                    }
                )
        return pd.DataFrame(rows)


class BanditPolicy:
    """UCB1 / epsilon-greedy bandit with a rule-table prior.

    name = "bandit_ucb" | "bandit_eps" depending on config.
    """

    name = "bandit_ucb"

    def __init__(
        self,
        cfg: PolicyConfig | None = None,
        *,
        algorithm: str = "ucb1",
        c: float = 1.2,
        epsilon: float = 0.15,
        prior: str = "rule_table",
    ) -> None:
        self.cfg = cfg or PolicyConfig()
        self.algorithm = algorithm
        self.name = "bandit_eps" if algorithm in {"epsilon", "epsilon_greedy"} else "bandit_ucb"
        self.c = c
        self.epsilon = epsilon
        self.prior = prior
        self.table = BanditTable()
        self.rng = Rng(0, "policy/bandit")
        self._last_decision_t = float("-inf")
        self._explorations = 0
        self._fight_decisions = 0
        self._last: tuple[PlayerStyle, BossMode] | None = None
        self._proposed: tuple[PlayerStyle, BossMode] | None = None
        self._read_only = False

    def reset(self, fight_seed: int) -> None:
        self.rng = Rng(fight_seed, "policy/bandit")
        self._last_decision_t = float("-inf")
        self._explorations = 0
        self._fight_decisions = 0
        self._last = None
        self._proposed = None
        if self.prior == "rule_table" and not self.table.counts:
            for style in PlayerStyle:
                if style == PlayerStyle.UNKNOWN:
                    continue
                for mode in BossMode:
                    if mode == BossMode.REPOSITION:
                        continue
                    self.table.update(style, mode, 1.0 if mode == COUNTER_TABLE[style] else 0.0)

    def decide(
        self,
        world: WorldSnapshot,
        features: FeatureVector,
        style: PlayerStyle,
        now: float,
        available: list[BossMode] | None = None,
    ) -> Decision | None:
        """Pick an arm for ``style``; log whether the choice was exploration.

        TODO(build):
            * skip unavailable arms (cooldowns) before normalising the UCB terms
            * if exploring, reason="explore (eps=0.15)" and emit EXPLORATION event
            * respect explore_cap_per_fight
        """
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
        explore = False
        if style == PlayerStyle.UNKNOWN:
            # UNKNOWN is a safety state, not an invitation to explore.  If the
            # boss is already in CHASE, keep pressure stable until perception has
            # evidence; the previous fallback to available[0] caused a CHASE/RANGED
            # oscillation every decision interval.
            if world.boss.mode == BossMode.CHASE:
                return None
            target = COUNTER_TABLE[style]
            if target not in available:
                return None
        elif self.algorithm in {"epsilon", "epsilon_greedy"} and self.rng.chance(self.epsilon):
            target = self.rng.choice(available)
            explore = True
        else:
            total = max(1, self.table.n_total(style))
            scores = {}
            for mode in available:
                count = self.table.n(style, mode)
                bonus = self.c * math.sqrt(math.log(total + 1) / count) if count else float("inf")
                scores[mode] = self.table.q(style, mode) + bonus
            target = max(available, key=lambda mode: (scores[mode], -list(BossMode).index(mode)))
            explore = target not in {max(available, key=lambda m: self.table.q(style, m))}
        if (
            target != world.boss.mode
            and world.boss.mode != BossMode.REPOSITION
            and world.boss.mode_elapsed < max(1.5, self.cfg.decision_interval * 1.5)
        ):
            return None
        cap = self.cfg.explore_cap_per_fight * (self._fight_decisions + 1)
        if explore and self._explorations + 1 > cap + 1e-9:
            target = max(available, key=lambda mode: self.table.q(style, mode))
            explore = False
        self._fight_decisions += 1
        if explore:
            self._explorations += 1
        self._proposed = (style, target)
        reason = f"{'explore' if explore else 'bandit'}: {style.value} -> {target.value}"
        return Decision(target, 1.0, reason, style, self.name, exploratory=explore)

    def decision_feedback(self, decision: Decision, accepted: bool) -> None:
        """Move a proposal into the learning queue only after the guard accepts it."""
        if accepted:
            self._last = (decision.player_style, decision.mode)
        else:
            self._proposed = None

    def observe(self, report: IntervalReport) -> None:
        if self._read_only or self._last is None or report.accepted_action is None:
            return
        choice = self._last
        self._last = None
        if choice[0] != PlayerStyle.UNKNOWN:
            self.table.update(*choice, report.reward(self.cfg.weights))

    def snapshot_state(self) -> dict:
        return {
            "algorithm": self.algorithm,
            "table": self.table.to_json(),
            "explorations": self._explorations,
        }

    # --- persistence --------------------------------------------------------
    def save(self, path: str) -> None:
        from countershift.telemetry.features import FEATURE_SCHEMA_VERSION

        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(
                {
                    "schema": FEATURE_SCHEMA_VERSION,
                    "feature_schema": FEATURE_SCHEMA_VERSION,
                    "policy_kind": self.name,
                    **self.snapshot_state(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def load(self, path: str, *, read_only: bool = False) -> None:
        import warnings

        from countershift.telemetry.features import FEATURE_SCHEMA_VERSION

        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("schema") != FEATURE_SCHEMA_VERSION:
            warnings.warn(
                "bandit artifact feature schema mismatch; starting fresh",
                RuntimeWarning,
                stacklevel=2,
            )
            self.table = BanditTable()
            self._read_only = read_only
            return
        self.table = BanditTable.from_json(data.get("table", data))
        self._read_only = read_only
