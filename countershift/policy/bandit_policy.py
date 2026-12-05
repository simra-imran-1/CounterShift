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

STATUS: STUB — formulation agreed, bodies pending.
"""

from __future__ import annotations

from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot
from countershift.policy.base import IntervalReport, PolicyConfig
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
        raise NotImplementedError

    def update(self, style: PlayerStyle, mode: BossMode, reward: float) -> None:
        raise NotImplementedError


class BanditPolicy:
    """UCB1 / epsilon-greedy bandit with a rule-table prior.

    name = "bandit_ucb" | "bandit_eps" depending on config.
    """

    name = "bandit_ucb"

    def __init__(self, cfg: PolicyConfig | None = None, *, algorithm: str = "ucb1",
                 c: float = 1.2, epsilon: float = 0.15, prior: str = "rule_table") -> None:
        self.cfg = cfg or PolicyConfig()
        self.algorithm = algorithm
        self.c = c
        self.epsilon = epsilon
        self.prior = prior
        self.table = BanditTable()

    def reset(self, fight_seed: int) -> None:
        raise NotImplementedError

    def decide(self, world: WorldSnapshot, features: FeatureVector,
               style: PlayerStyle, now: float) -> Decision | None:
        """Pick an arm for ``style``; log whether the choice was exploration.

        TODO(build):
            * skip unavailable arms (cooldowns) before normalising the UCB terms
            * if exploring, reason="explore (eps=0.15)" and emit EXPLORATION event
            * respect explore_cap_per_fight
        """
        raise NotImplementedError("BanditPolicy.decide")

    def observe(self, report: IntervalReport) -> None:
        raise NotImplementedError

    def snapshot_state(self) -> dict:
        raise NotImplementedError

    # --- persistence --------------------------------------------------------
    def save(self, path: str) -> None:
        raise NotImplementedError

    def load(self, path: str, *, read_only: bool = False) -> None:
        raise NotImplementedError
