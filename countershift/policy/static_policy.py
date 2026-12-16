"""Static boss policies used as honest evaluation controls."""

from __future__ import annotations

from countershift.core.types import BossMode, Decision, PlayerStyle, WorldSnapshot
from countershift.policy.base import IntervalReport, PolicyConfig
from countershift.telemetry.features import FeatureVector


class StaticPolicy:
    """Keep requesting one mode, without changing the combat implementation."""

    def __init__(self, mode: BossMode, cfg: PolicyConfig | None = None) -> None:
        self.mode = mode
        self.cfg = cfg or PolicyConfig()
        self.name = f"static_{mode.value}"
        self._last_decision_t = float("-inf")

    def reset(self, fight_seed: int) -> None:
        self._last_decision_t = float("-inf")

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
        if world.boss.mode == self.mode:
            return None
        self._last_decision_t = now
        if available is not None and self.mode not in available:
            return None
        return Decision(self.mode, 1.0, f"static: {self.mode.value}", style, self.name)

    def observe(self, report: IntervalReport) -> None:
        return None

    def snapshot_state(self) -> dict:
        return {"mode": self.mode.value}
