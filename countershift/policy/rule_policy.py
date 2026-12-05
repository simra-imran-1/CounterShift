"""Baseline adaptive boss: a hand-written counter table. THE SAFETY NET.

WHY THIS EXISTS
    The proposal calls for a "guaranteed working adaptive boss" before any learning.
    This is it. It is also the control condition: if the bandit cannot beat this table
    in headless evaluation, the learning is not helping and that is a finding worth
    reporting (and a much better report than a broken one).

THE COUNTER TABLE (v1 — tune in the balance pass)
    ┌───────────────┬──────────────────┬─────────────────────────────────────────┐
    │ Player style  │ Boss mode        │ Why                                     │
    ├───────────────┼──────────────────┼─────────────────────────────────────────┤
    │ AGGRESSIVE    │ SHIELD           │ rushing into a shield gets you riposted │
    │ DEFENSIVE     │ RANGED           │ refuse to let them camp at range        │
    │ HIT_AND_RUN   │ SLAM             │ punishes retreat paths + burst windows  │
    │ UNKNOWN       │ CHASE            │ safe default, keeps pressure on         │
    └───────────────┴──────────────────┴─────────────────────────────────────────┘

    Secondary rule: if a mode is on cooldown or just failed (e.g. slam whiffed),
    fall through to a ranked alternates list instead of freezing. That fallthrough is
    where most "the adaptive boss looks dumb" bugs come from.

    Tertiary rule (health bracket): below enrage_hp_frac, prefer RANGED/SLAM (the boss
    becomes desperate) — this is a flavour decision that also makes the last third of
    the fight feel distinct.

STATUS: STUB — table agreed, bodies pending.
"""

from __future__ import annotations

from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot
from countershift.policy.base import IntervalReport, PolicyConfig
from countershift.telemetry.features import FeatureVector

COUNTER_TABLE: dict[PlayerStyle, BossMode] = {
    PlayerStyle.AGGRESSIVE: BossMode.SHIELD,
    PlayerStyle.DEFENSIVE: BossMode.RANGED,
    PlayerStyle.HIT_AND_RUN: BossMode.SLAM,
    PlayerStyle.UNKNOWN: BossMode.CHASE,
}

#: Ordered fallbacks per style, used when the primary is unavailable.
FALLBACKS: dict[PlayerStyle, tuple[BossMode, ...]] = {
    PlayerStyle.AGGRESSIVE: (BossMode.SHIELD, BossMode.CHASE, BossMode.SLAM, BossMode.RANGED),
    PlayerStyle.DEFENSIVE: (BossMode.RANGED, BossMode.SLAM, BossMode.CHASE, BossMode.SHIELD),
    PlayerStyle.HIT_AND_RUN: (BossMode.SLAM, BossMode.SHIELD, BossMode.RANGED, BossMode.CHASE),
    PlayerStyle.UNKNOWN: (BossMode.CHASE, BossMode.RANGED, BossMode.SHIELD, BossMode.SLAM),
}


class RulePolicy:
    """Deterministic counter-table policy. Explainable, debuggable, always on.

    TODO(build):
        * respect decision_interval + Boss.can_switch
        * skip decisions while the detected style is younger than min_style_hold
        * emit a Decision with reason="rule: AGGRESSIVE -> SHIELD (primary)"
          so the HUD and the report can show *why*, not just *what*
        * no learning in ``observe`` — but DO log the report for comparison
    """

    name = "rule_based"

    def __init__(self, cfg: PolicyConfig | None = None) -> None:
        self.cfg = cfg or PolicyConfig()

    def reset(self, fight_seed: int) -> None:
        raise NotImplementedError

    def decide(self, world: WorldSnapshot, features: FeatureVector,
               style: PlayerStyle, now: float) -> Decision | None:
        raise NotImplementedError("RulePolicy.decide")

    def observe(self, report: IntervalReport) -> None:
        raise NotImplementedError

    def snapshot_state(self) -> dict:
        raise NotImplementedError
