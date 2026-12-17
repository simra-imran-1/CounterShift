"""Construction of the three supported boss policy families."""

from countershift.core.types import BossMode
from countershift.policy.base import PolicyConfig
from countershift.policy.rule_policy import RulePolicy
from countershift.policy.static_policy import StaticPolicy


def build_policy(kind: str, cfg=None, *, seed: int = 0):
    """Build a static, rule-based, or Q-learning policy."""
    policy_cfg = cfg if isinstance(cfg, PolicyConfig) else PolicyConfig.from_config(cfg) if cfg else PolicyConfig()
    static = {"static_chase": BossMode.CHASE, "static_ranged": BossMode.RANGED, "static_shield": BossMode.SHIELD, "static_slam": BossMode.SLAM}
    if kind in static:
        return StaticPolicy(static[kind], policy_cfg)
    if kind == "rule_based":
        return RulePolicy(policy_cfg)
    if kind == "q_learning":
        from countershift.policy.qlearning import QLearningPolicy
        get = cfg.get if cfg is not None else lambda key, default=None: default
        return QLearningPolicy(policy_cfg, alpha=float(get("policy.qlearning.alpha", 0.25)), gamma=float(get("policy.qlearning.gamma", 0.50)), eps0=float(get("policy.qlearning.epsilon_start", 0.30)), eps_min=float(get("policy.qlearning.epsilon_min", 0.05)), eps_decay=float(get("policy.qlearning.epsilon_decay", 0.97)), prior="rule_table", prior_strength=float(get("policy.qlearning.prior_strength", policy_cfg.prior_strength)))
    raise ValueError(f"unknown policy {kind!r}; valid kinds: {', '.join((*static, 'rule_based', 'q_learning'))}")
