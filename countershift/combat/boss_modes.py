"""The four boss behavior modes — one class each, registered by BossMode.

WHY THIS EXISTS
    The FSM from the proposal lives here: each mode is an isolated state machine with its
    own timers, telegraphs, and exit conditions. Isolating them means the AI layer only
    ever picks a *mode name*; it never touches movement math.

CONTRACT
    on_enter(ctx)            -> set timers, play the "tell"
    tick(ctx, dt) -> BossMode | None   -> act; optionally self-exit
    on_exit(ctx)             -> clean up (drop shield, cancel telegraph)

    Rules that make it feel fair (see docs/decisions.md):
      * A committed attack (slam active, melee active) ALWAYS completes.
      * No damaging mode fires without a visible wind-up of >= telegraph_min_duration.
      * Shield can be broken early by enough damage (feels earned, not arbitrary).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from countershift.core.types import BossMode, Vec2, WorldSnapshot
from countershift.utils.geometry import normalize


@dataclass
class ModeContext:
    """Everything a mode needs, without letting it reach into the whole game.

    Assembled by ``play/fight.py`` each tick: the boss body, the world snapshot, and the
    three callbacks that let a mode *do* something (deal damage, spawn a volley).
    """

    boss: object  # entities.boss.Boss
    world: WorldSnapshot
    attack_melee: object  # callable(facing, reach, arc_deg, damage) -> None
    spawn_volley: object  # callable(count, spread_deg) -> None
    slam_impact: object  # callable(radius, damage, knockback) -> None
    rng: object = None
    state: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.state, dict):
            raise TypeError("ModeContext.state must be a dict shared with the fight")


class BossModeBase:
    """Common interface + shared helpers for the modes."""

    mode: BossMode = BossMode.REPOSITION

    def on_enter(self, ctx: ModeContext) -> None:
        ctx.state.clear()

    def tick(self, ctx: ModeContext, dt: float) -> BossMode | None:
        raise NotImplementedError

    def on_exit(self, ctx: ModeContext) -> None:
        boss = ctx.boss
        boss.shield_hp_mult = 1.0
        boss.vulnerable_t = 0.0

    # --- shared helpers -----------------------------------------------------
    @staticmethod
    def player_pos(ctx: ModeContext) -> Vec2:
        return ctx.world.player.pos

    @staticmethod
    def distance_to_player(ctx: ModeContext) -> float:
        boss, p = ctx.boss, ctx.world.player.pos
        return math.hypot(p[0] - boss.pos[0], p[1] - boss.pos[1])

    def face_and_close(self, ctx: ModeContext, speed: float, dt: float) -> None:
        ctx.boss.move_toward(self.player_pos(ctx), speed, dt)

    def kite_to_range(
        self, ctx: ModeContext, ideal: float, speed: float, dt: float, band: float = 60.0
    ) -> None:
        """Approach if too far, back off if too close, strafe when inside the band."""
        dist = self.distance_to_player(ctx)
        if dist > ideal + band:
            self.face_and_close(ctx, speed, dt)
        elif dist < ideal - band:
            ctx.boss.move_away_from(self.player_pos(ctx), speed, dt)
        else:
            direction = 1 if (ctx.state.get("strafe_dir") or 1) >= 0 else -1
            ctx.boss.strafe(self.player_pos(ctx), speed * 0.7, dt, direction)


class ChaseMode(BossModeBase):
    """Melee pressure. Closes distance, telegraphs (0.45 s) -> swipe arc -> recovery.

    COUNTERS: aggressive players who stand and trade.
    BEATEN BY: hit-and-run players who bait the swipe and punish the 0.35 s recovery.
    """

    mode = BossMode.CHASE

    def on_enter(self, ctx: ModeContext) -> None:
        ctx.state.clear()
        ctx.state.update({"phase": "approach", "t": 0.0, "last_dist": None, "retreat_t": 0.0})

    def tick(self, ctx: ModeContext, dt: float) -> BossMode | None:
        s, boss_stats = ctx.state, ctx.boss.stats
        s["t"] = max(0.0, s["t"] - dt)
        dist = self.distance_to_player(ctx)
        last_dist = s.get("last_dist")
        if last_dist is not None and dist > last_dist + 1e-3:
            s["retreat_t"] += dt
        else:
            s["retreat_t"] = max(0.0, s["retreat_t"] - dt)
        s["last_dist"] = dist

        if s["phase"] == "approach":
            if s["retreat_t"] >= boss_stats.retreat_patience:
                return BossMode.REPOSITION
            self.face_and_close(ctx, boss_stats.chase_speed, dt)
            if dist <= boss_stats.melee_range:
                s["phase"] = "windup"
                s["t"] = boss_stats.melee_windup
                ctx.boss.halt()
                if ctx.boss.next_windup_required:
                    ctx.boss.start_telegraph(boss_stats.melee_windup)
                else:
                    s["t"] = 0.0
            return None

        if s["phase"] == "windup":
            ctx.boss.halt()
            if s["t"] <= 0.0:
                ctx.attack_melee(
                    ctx.boss.facing,
                    boss_stats.melee_range,
                    boss_stats.melee_arc_deg,
                    boss_stats.melee_damage,
                )
                s["phase"] = "active"
                s["t"] = boss_stats.melee_active
            return None

        if s["phase"] == "active":
            if s["t"] <= 0.0:
                s["phase"] = "recovery"
                s["t"] = boss_stats.melee_recovery
            return None

        # recovery: a real punish window
        if s["t"] <= 0.0:
            s["phase"] = "approach"
        return None

    @property
    def recovery_active(self) -> bool:
        return False


class RangedMode(BossModeBase):
    """Kiting + volley fire. Holds ``preferred_range`` and fires telegraphed volleys.

    COUNTERS: campers and passive players who never close the gap.
    BEATEN BY: constant pressure — the wind-up is the gap to close through.
    """

    mode = BossMode.RANGED

    def on_enter(self, ctx: ModeContext) -> None:
        direction = 1
        if ctx.rng is not None:
            direction = 1 if ctx.rng.random() < 0.5 else -1
        ctx.state.clear()
        ctx.state.update(
            {
                "phase": "kite",
                "t": 0.0,
                "fire_cd": ctx.boss.stats.fire_interval,
                "strafe_dir": direction,
                "pressured": 0.0,
            }
        )

    def tick(self, ctx: ModeContext, dt: float) -> BossMode | None:
        s, bs = ctx.state, ctx.boss.stats
        s["t"] = max(0.0, s["t"] - dt)
        s["fire_cd"] = max(0.0, s["fire_cd"] - dt)
        dist = self.distance_to_player(ctx)

        # self-exit: the player is smothering us
        if dist < bs.pressure_exit_range:
            s["pressured"] += dt
        else:
            s["pressured"] = max(0.0, s["pressured"] - dt)
        if s["pressured"] >= bs.pressure_exit_time:
            return BossMode.REPOSITION

        if s["phase"] == "windup":
            ctx.boss.halt()
            if s["t"] <= 0.0:
                ctx.spawn_volley(bs.volley_count, bs.volley_spread_deg)
                s["phase"] = "kite"
                s["fire_cd"] = bs.fire_interval * (
                    bs.enrage_interval_mult if ctx.boss.hp_frac <= bs.enrage_hp_frac else 1.0
                )
            return None

        self.kite_to_range(ctx, bs.preferred_range, bs.ranged_speed, dt, bs.range_band)
        if s["fire_cd"] <= 0.0:
            s["phase"] = "windup"
            s["t"] = bs.fire_windup
            if ctx.boss.next_windup_required:
                ctx.boss.start_telegraph(bs.fire_windup)
            else:
                s["t"] = 0.0
        return None


class ShieldMode(BossModeBase):
    """Defensive stance with a punishing riposte.

    COUNTERS: rushers — attacking into the shield costs them a counter-hit.
    BEATEN BY: patience — the shield drops after ``shield_hold`` and leaves a
    ``shield_drop_vulnerable`` window where damage is doubled.
    """

    mode = BossMode.SHIELD

    def on_enter(self, ctx: ModeContext) -> None:
        boss = ctx.boss
        boss.shield_hp_mult = boss.stats.shield_damage_mult
        boss.shield_blocked = 0.0
        ctx.state.clear()
        ctx.state.update({"phase": "hold", "t": boss.stats.shield_hold})

    def tick(self, ctx: ModeContext, dt: float) -> BossMode | None:
        s, bs = ctx.state, ctx.boss.stats
        boss = ctx.boss
        s["t"] = max(0.0, s["t"] - dt)

        if s["phase"] == "hold":
            boss.shield_hp_mult = bs.shield_damage_mult
            # drift toward the player slowly: a shield that cowers is not a threat
            if self.distance_to_player(ctx) > bs.melee_range:
                self.face_and_close(ctx, bs.shield_speed, dt)
            else:
                boss.halt()

            if boss.shield_blocked >= bs.shield_break_threshold:
                s["phase"], s["t"] = "counter", bs.counter_window  # broken early
            elif s["t"] <= 0.0:
                s["phase"], s["t"] = "drop", bs.shield_drop_vulnerable
                boss.shield_hp_mult = 1.0
                boss.vulnerable_t = bs.shield_drop_vulnerable
            return None

        if s["phase"] == "counter":
            boss.shield_hp_mult = 1.0
            if s["t"] <= 0.0 or s["t"] > bs.counter_window - dt * 1.5:
                ctx.attack_melee(
                    normalize(
                        (
                            self.player_pos(ctx)[0] - boss.pos[0],
                            self.player_pos(ctx)[1] - boss.pos[1],
                        )
                    ),
                    bs.melee_range,
                    bs.melee_arc_deg,
                    bs.counter_damage,
                )
                s["phase"], s["t"] = "drop", bs.shield_drop_vulnerable
                boss.vulnerable_t = bs.shield_drop_vulnerable
            return None

        # vulnerable drop finished: hand control back to the policy layer
        if s["t"] <= 0.0:
            return BossMode.REPOSITION
        return None

    def on_exit(self, ctx: ModeContext) -> None:
        super().on_exit(ctx)
        ctx.boss.shield_hp_mult = 1.0


class SlamMode(BossModeBase):
    """Area denial. Long expanding ring, then a real recovery.

    COUNTERS: cornered / low-mobility players, and dodge-spam (the long recovery is the
    reward for staying calm).
    BEATEN BY: disciplined spacing — stay outside slam_radius, step in during recovery.
    """

    mode = BossMode.SLAM

    def on_enter(self, ctx: ModeContext) -> None:
        boss = ctx.boss
        ctx.state.clear()
        ctx.state.update({"phase": "windup", "t": boss.stats.slam_windup})
        if boss.next_windup_required:
            boss.start_telegraph(boss.stats.slam_windup)
        else:
            ctx.state["t"] = 0.0
        boss.halt()

    def tick(self, ctx: ModeContext, dt: float) -> BossMode | None:
        s, bs = ctx.state, ctx.boss.stats
        boss = ctx.boss
        s["t"] = max(0.0, s["t"] - dt)
        boss.halt()

        if s["phase"] == "windup":
            if s["t"] <= 0.0:
                ctx.slam_impact(bs.slam_radius, bs.slam_damage, bs.slam_knockback)
                boss.slam_cd = bs.slam_cooldown
                s["phase"], s["t"] = "active", bs.slam_active
            return None

        if s["phase"] == "active":
            if s["t"] <= 0.0:
                s["phase"], s["t"] = "recovery", bs.slam_recovery
            return None

        if s["t"] <= 0.0:
            return BossMode.REPOSITION  # D2: neutral beat after a committed mode
        return None


class RepositionMode(BossModeBase):
    """Neutral transition mode: reset spacing, drop telegraphs, look deliberate.

    Without a neutral beat, mode switching reads as a glitch. This is the mode that
    gives the "the boss is thinking" feeling.
    """

    mode = BossMode.REPOSITION

    def on_enter(self, ctx: ModeContext) -> None:
        ctx.state.clear()
        ctx.state.update({"t": ctx.boss.stats.reposition_time})

    def tick(self, ctx: ModeContext, dt: float) -> BossMode | None:
        s = ctx.state
        s["t"] = max(0.0, s["t"] - dt)
        dist = self.distance_to_player(ctx)
        if dist < 160:
            ctx.boss.move_away_from(self.player_pos(ctx), 120.0, dt)
        elif dist > 380:
            ctx.boss.move_toward(self.player_pos(ctx), 120.0, dt)
        else:
            ctx.boss.strafe(self.player_pos(ctx), 80.0, dt, 1)
        return BossMode.CHASE if s["t"] <= 0.0 else None


class BossModeRegistry:
    """Holds one instance of each mode and validates transitions."""

    def __init__(self) -> None:
        self._modes: dict[BossMode, BossModeBase] = {}

    def register(self, impl: BossModeBase) -> None:
        self._modes[impl.mode] = impl

    def get(self, mode: BossMode) -> BossModeBase:
        if mode not in self._modes:
            raise KeyError(f"no mode registered for {mode!r}")
        return self._modes[mode]

    def can_enter(self, boss, mode: BossMode) -> tuple[bool, str]:
        """Cooldown / availability rules. Returns (allowed, reason-if-not)."""
        if mode not in self._modes:
            return False, f"unknown mode {mode.value}"
        if mode == BossMode.SLAM and boss.slam_cd > 0.0:
            return False, f"slam on cooldown ({boss.slam_cd:.2f}s)"
        if mode == boss.mode:
            return False, "already in that mode"
        if not boss.can_switch():
            return False, "min dwell not elapsed"
        return True, ""


def default_registry() -> BossModeRegistry:
    """The four modes plus the neutral beat, ready to use."""
    registry = BossModeRegistry()
    for impl in (ChaseMode(), RangedMode(), ShieldMode(), SlamMode(), RepositionMode()):
        registry.register(impl)
    return registry
