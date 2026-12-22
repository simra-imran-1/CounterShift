"""Glue between telemetry/style estimates and the policy layer."""

from __future__ import annotations

import contextlib
from collections.abc import Iterable
from typing import Protocol

from countershift.core.events import Event, EventKind
from countershift.core.types import BossMode, Decision, FightPhase, PlayerStyle, WorldSnapshot
from countershift.policy.base import IntervalReport, Policy
from countershift.telemetry.features import FeatureVector


class StyleSource(Protocol):
    def update(self, world: WorldSnapshot) -> tuple[PlayerStyle, float, FeatureVector]: ...


class FakeStyleSource:
    """Small deterministic source for controller tests and demos."""

    def __init__(self, styles: Iterable[PlayerStyle], feature: FeatureVector | None = None) -> None:
        self.styles = iter(styles)
        self.current = PlayerStyle.UNKNOWN
        self.feature = feature or FeatureVector({}, 0.0, 0.0, 0)

    def update(self, world: WorldSnapshot) -> tuple[PlayerStyle, float, FeatureVector]:
        with contextlib.suppress(StopIteration):
            self.current = next(self.styles)
        return self.current, 1.0, self.feature


class AIController:
    """Owns policy cadence and interval feedback."""

    def __init__(
        self, fight, policy: Policy, style_source: StyleSource, cfg=None
    ) -> None:
        self.fight = fight
        self.policy = policy
        self.style_source = style_source
        self.cfg = cfg
        self.last_style = PlayerStyle.UNKNOWN
        self.last_style_hold = 0.0
        self.last_decision: Decision | None = None
        self.last_mode = fight.boss.mode
        self._last_report_t = fight.clock.now
        self._last_dealt = fight.damage_dealt
        self._last_taken = fight.damage_taken
        self._last_switches = fight.boss.switch_count
        self._terminal_sent = False
        self._interval_mode_time: dict[BossMode, float] = {}
        self._interval_style_changed = False
        self._interval_last_style: PlayerStyle | None = None
        self._pending_action: BossMode | None = None
        self.style_counts: dict[str, int] = {}
        self.style_correct = 0
        self.style_observations = 0
        self.style_ticks = 0
        self.style_unknown_ticks = 0
        self.converged = False
        self.last_switch_t: float | None = None
        self.style_transitions: list[tuple[float, PlayerStyle]] = []
        self.last_switch_toast: str = ""
        self.converge_time: float | None = None
        self.counter_matches = 0
        self.counter_decisions = 0
        self.policy.reset(fight.seed)

    def _available(self) -> list[BossMode]:
        modes = [
            mode
            for mode in BossMode
            if (mode != self.fight.boss.mode or getattr(self.policy, "name", "") == "q_learning")
            and mode != BossMode.REPOSITION
            and (
                mode == self.fight.boss.mode
                or self.fight.registry.can_enter(self.fight.boss, mode)[0]
            )
        ]
        return modes

    def _learner_values(self, style: PlayerStyle, available: list[BossMode]):
        """Return current-mode and best-alternative values when the policy exposes them."""
        if style == PlayerStyle.UNKNOWN or not hasattr(self.policy, "value_for"):
            return None, None
        current = self.policy.value_for(style, self.fight.boss.mode, self.fight.snapshot())
        values = [self.policy.value_for(style, mode, self.fight.snapshot()) for mode in available]
        values = [value for value in values if value is not None]
        return current, max(values) if values else None

    def _emit(self, kind: EventKind, **data) -> None:
        if self.fight.bus is not None:
            self.fight.bus.emit(Event(kind, self.fight.clock.now, data))

    def _report(self, terminal: bool = False) -> None:
        now = self.fight.clock.now
        chosen_mode = self.last_mode
        if self._interval_mode_time:
            chosen_mode = max(self._interval_mode_time, key=self._interval_mode_time.get)
        report = IntervalReport(
            damage_dealt=self.fight.damage_dealt - self._last_dealt,
            damage_taken=self.fight.damage_taken - self._last_taken,
            player_style_guess=self.last_style,
            chosen_mode=chosen_mode,
            switches=self.fight.boss.switch_count - self._last_switches,
            duration=max(0.0, now - self._last_report_t),
            fight_won=bool(self.fight.outcome and self.fight.outcome.value == "boss_win"),
            next_style=self.last_style,
            next_phase=self._phase(),
            boss_phase=self._phase(),
            accepted_action=self._pending_action,
            available_actions=tuple(self._available()),
            terminal=terminal,
            style_changed=self._interval_style_changed,
            player_max_hp=self.fight.player.stats.max_hp,
            boss_max_hp=self.fight.boss.stats.max_hp,
        )
        self.policy.observe(report)
        weights = getattr(getattr(self.policy, "cfg", None), "weights", None)
        self._emit(
            EventKind.POLICY_UPDATE,
            reward=report.reward(weights),
            terminal=terminal,
            mode=report.chosen_mode.value,
            style=report.player_style_guess.value,
        )
        self._last_report_t = now
        self._last_dealt = self.fight.damage_dealt
        self._last_taken = self.fight.damage_taken
        self._last_switches = self.fight.boss.switch_count
        self._interval_mode_time.clear()
        self._interval_style_changed = False
        self._interval_last_style = self.last_style
        self._pending_action = None

    def _phase(self) -> int:
        hp = self.fight.boss.hp / max(self.fight.boss.stats.max_hp, 1e-9)
        return 1 if hp > 2 / 3 else 2 if hp > 1 / 3 else 3

    def on_ai_tick(self, world: WorldSnapshot, dt: float) -> None:
        style, hold_time, features = self.style_source.update(world)
        self.style_counts[style.value] = self.style_counts.get(style.value, 0) + 1
        self.style_ticks += 1
        self.style_unknown_ticks += int(style == PlayerStyle.UNKNOWN)
        if hasattr(self.fight, "style_counts"):
            self.fight.style_counts = dict(self.style_counts)
        if style != PlayerStyle.UNKNOWN and self.converge_time is None:
            self.converge_time = world.t
            self.converged = True
        true_style = getattr(self.style_source, "style_true", "")
        if true_style and style.value == true_style:
            self.style_correct += 1
        if style != PlayerStyle.UNKNOWN:
            self.style_observations += 1
        self._interval_mode_time[world.boss.mode] = (
            self._interval_mode_time.get(world.boss.mode, 0.0) + dt
        )
        if self._interval_last_style is None:
            self._interval_last_style = style
        elif style != self._interval_last_style:
            self._interval_style_changed = True
            self._interval_last_style = style
            self.style_transitions.append((world.t, style))
        self.last_style, self.last_style_hold = style, hold_time
        if self.fight.is_over:
            if not self._terminal_sent:
                self._report(terminal=True)
                self._terminal_sent = True
            return
        if world.phase == FightPhase.WARMUP:
            return
        if world.t - self._last_report_t >= self.policy.cfg.decision_interval:
            self._report()
        available = self._available()
        decision = self.policy.decide(world, features, style, world.t, available=available)
        if (
            decision is None
            and self.last_decision is not None
            and world.boss.mode == BossMode.REPOSITION
        ):
            decision = Decision(
                self.last_decision.mode,
                self.last_decision.confidence,
                f"reassert: {self.last_decision.mode.value}",
                style,
                self.policy.name,
            )
        if decision is None:
            return
        accepted = decision
        if accepted.exploratory:
            self._emit(EventKind.EXPLORATION, mode=accepted.mode.value, policy=accepted.policy_name)
        keep_current = (
            getattr(self.policy, "name", "") == "q_learning"
            and accepted.mode == world.boss.mode
            and world.boss.mode != BossMode.REPOSITION
        )
        requested = keep_current or self.fight.request_mode(
            accepted.mode, accepted.reason, windup_required=accepted.requires_windup
        )
        if requested:
            self.last_decision = accepted
            self.last_mode = accepted.mode
            if not keep_current and (
                accepted.player_style != PlayerStyle.UNKNOWN
                and not accepted.exploratory
                and not accepted.reason.startswith("reassert:")
            ):
                self.last_switch_t = world.t
                self.last_switch_toast = accepted.reason
            self._pending_action = accepted.mode
            if not keep_current and accepted.player_style != PlayerStyle.UNKNOWN:
                self.counter_decisions += 1
                configured = self.cfg.get("policy.rule.counter_table", {}) if self.cfg else {}
                expected = configured.get(accepted.player_style.value) if configured else None
                if expected is None:
                    from countershift.policy.rule_policy import COUNTER_TABLE

                    expected = COUNTER_TABLE[accepted.player_style].value
                follow_up = getattr(self.policy.cfg, "aggressive_follow_up", "")
                self.counter_matches += int(
                    accepted.mode.value == expected
                    or (
                        accepted.player_style == PlayerStyle.AGGRESSIVE
                        and accepted.mode.value == follow_up
                    )
                )
            feedback = getattr(self.policy, "decision_feedback", None)
            if feedback:
                feedback(accepted, True)
        else:
            feedback = getattr(self.policy, "decision_feedback", None)
            if feedback:
                feedback(accepted, False)
