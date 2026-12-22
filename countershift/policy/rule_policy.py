"""Baseline adaptive boss: a hand-written counter table. THE SAFETY NET.

WHY THIS EXISTS
    The proposal calls for a "guaranteed working adaptive boss" before any learning.
    This is it. It is also the control condition: if learning cannot beat this table
    in headless evaluation, the learning is not helping and that is a finding worth
    reporting (and a much better report than a broken one).

THE COUNTER TABLE (v1 — tune in the balance pass)
    ┌───────────────┬──────────────────┬─────────────────────────────────────────┐
    │ Player style  │ Boss mode        │ Why                                     │
    ├───────────────┼──────────────────┼─────────────────────────────────────────┤
    │ AGGRESSIVE    │ SHIELD           │ rushing into a shield gets you riposted │
    │ DEFENSIVE     │ RANGED           │ refuse to let them camp at range        │
    │  (in turn)    │ then SLAM        │ punishes staying in close after it      │
    │ HIT_AND_RUN   │ CHASE            │ measured best static response            │
    │ UNKNOWN       │ CHASE            │ safe default, keeps pressure on         │
    └───────────────┴──────────────────┴─────────────────────────────────────────┘

    Secondary rule: if a mode is on cooldown or just failed (e.g. slam whiffed),
    fall through to a ranked alternates list instead of freezing. That fallthrough is
    where most "the adaptive boss looks dumb" bugs come from.

    Tertiary rule (health bracket): below enrage_hp_frac, prefer RANGED/SLAM (the boss
    becomes desperate) — this is a flavour decision that also makes the last third of
    the fight feel distinct.

The policy is intentionally deterministic: all variability comes from the observed style
and the configured availability/cooldowns.
"""

from __future__ import annotations

from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot
from countershift.policy.base import IntervalReport, PolicyConfig
from countershift.telemetry.features import FeatureVector

COUNTER_TABLE: dict[PlayerStyle, BossMode] = {
    PlayerStyle.AGGRESSIVE: BossMode.SHIELD,
    PlayerStyle.DEFENSIVE: BossMode.RANGED,
    PlayerStyle.HIT_AND_RUN: BossMode.CHASE,
    PlayerStyle.UNKNOWN: BossMode.CHASE,
}

#: Ordered fallbacks per style, used when the primary is unavailable.
FALLBACKS: dict[PlayerStyle, tuple[BossMode, ...]] = {
    PlayerStyle.AGGRESSIVE: (BossMode.SHIELD, BossMode.CHASE, BossMode.SLAM, BossMode.RANGED),
    PlayerStyle.DEFENSIVE: (BossMode.RANGED, BossMode.SLAM, BossMode.CHASE, BossMode.SHIELD),
    PlayerStyle.HIT_AND_RUN: (BossMode.CHASE, BossMode.SLAM, BossMode.RANGED, BossMode.SHIELD),
    PlayerStyle.UNKNOWN: (BossMode.CHASE, BossMode.RANGED, BossMode.SHIELD, BossMode.SLAM),
}


class RulePolicy:
    """Deterministic counter-table policy. Explainable, debuggable, always on.

    Policy behavior:
        * respect decision_interval + Boss.can_switch
        * skip decisions while the detected style is younger than min_style_hold
        * emit a Decision with reason="rule: AGGRESSIVE -> SHIELD (primary)"
          so the HUD and the report can show *why*, not just *what*
        * no learning in ``observe`` — but DO log the report for comparison
    """

    name = "rule_based"

    def __init__(self, cfg: PolicyConfig | None = None) -> None:
        self.cfg = cfg or PolicyConfig()
        self._last_decision_t = float("-inf")
        self._reports: list[IntervalReport] = []
        self._decisions = 0
        self._unknown_since: float | None = None
        self._probe_index = 0
        self._last_style = PlayerStyle.UNKNOWN
        self._style_since = 0.0
        self._follow_up_due = False

    def reset(self, fight_seed: int) -> None:
        self._last_decision_t = float("-inf")
        self._reports.clear()
        self._decisions = 0
        self._unknown_since = None
        self._probe_index = 0
        self._last_style = PlayerStyle.UNKNOWN
        self._style_since = 0.0
        self._follow_up_due = False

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
        if style != self._last_style:
            self._last_style, self._style_since = style, now
        if (
            style != PlayerStyle.UNKNOWN
            and now - self._style_since < self.cfg.min_new_style_seconds
        ):
            return None
        available = list(BossMode) if available is None else list(available)
        configured = self.cfg.counter_table.get(style.value) if self.cfg.counter_table else None
        target = BossMode(configured) if configured else COUNTER_TABLE.get(style, BossMode.CHASE)
        reason = "primary"
        if style == PlayerStyle.UNKNOWN:
            if self._unknown_since is None:
                self._unknown_since = now
            if now - self._unknown_since > 8.0:
                probes = (BossMode.CHASE, BossMode.SLAM, BossMode.RANGED)
                target = probes[self._probe_index % len(probes)]
                self._probe_index += 1
                reason = "probe: unknown-style rotation"
        else:
            self._unknown_since = None
        hp_frac = world.boss.hp / max(world.boss.max_hp, 1e-9)
        if hp_frac <= self.cfg.enrage_hp_frac and style != PlayerStyle.UNKNOWN:
            # Enrage is allowed to close with the style's ranked counters only;
            # the old style-agnostic RANGED/SLAM override was actively harmful to
            # aggressive players.
            ranked = FALLBACKS.get(style, FALLBACKS[PlayerStyle.UNKNOWN])[:2]
            target = next((m for m in ranked if m in available), target)
            reason = "enrage-ranked"
        if style == PlayerStyle.AGGRESSIVE and self.cfg.aggressive_follow_up:
            follow_up = BossMode(self.cfg.aggressive_follow_up)
            if world.boss.mode == target:
                # Let the shield finish; the slam comes next.
                self._follow_up_due = True
                return None
            if world.boss.mode == follow_up:
                # Never cancel a slam during its warning. Once it has landed, raise the
                # shield at once so a player who keeps swinging is blocked.
                self._follow_up_due = False
                if world.boss.telegraph_active:
                    return None
            elif self._follow_up_due and follow_up in available:
                target, reason = follow_up, "follow-up"
        # Do not treat the active mode as unavailable.  If the policy's target is already
        # active, let the mode FSM continue instead of switching to an unrelated fallback.
        if target == world.boss.mode:
            return None
        if target not in available:
            original = target
            target = next(
                (m for m in FALLBACKS.get(style, FALLBACKS[PlayerStyle.UNKNOWN]) if m in available),
                BossMode.CHASE,
            )
            reason = f"fallback: {original.value} unavailable"
        self._decisions += 1
        return Decision(
            target,
            1.0,
            f"rule: {style.value.upper()} -> {target.value.upper()} ({reason})",
            style,
            self.name,
        )

    def observe(self, report: IntervalReport) -> None:
        self._reports.append(report)
        if len(self._reports) > 256:
            del self._reports[:-256]

    def snapshot_state(self) -> dict:
        return {
            "table": {k.value: v.value for k, v in COUNTER_TABLE.items()},
            "decisions": self._decisions,
            "reports": len(self._reports),
        }
