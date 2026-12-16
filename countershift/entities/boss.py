"""The boss entity: stats, phase state, and the FSM *host*.

WHY THIS EXISTS
    This file is deliberately dumb about AI. It owns health, physics, and *which mode is
    currently active*, and exposes an API each mode implementation calls. The smart part
    (which mode to choose) lives in ``policy``. Keeping them apart is the whole
    architecture: swap the policy, keep the body.

    A mode is a small state machine registered in ``combat/boss_modes.py``:

        on_enter(boss, world)          -> set timers, play the "tell"
        tick(boss, world, dt)          -> act; optionally self-exit
        on_exit(boss, world)           -> clean up (drop shield, cancel telegraph)

    ``set_mode`` enforces the fairness rules that make adaptation read as intentional
    rather than twitchy: minimum dwell, no switching out of a live telegraph except by
    *restarting* the wind-up (decision D5), and a neutral beat after committed modes
    (decision D2).
"""

from __future__ import annotations

from dataclasses import dataclass

from countershift.core.arena import Arena
from countershift.core.types import BossMode, BossSnapshot, Vec2
from countershift.utils.geometry import normalize


@dataclass
class BossStats:
    """Tunables; filled from ``config.boss``. Units: px/s, seconds, hp, degrees."""

    name: str = "THE ADAPTIVE"
    max_hp: float = 600.0
    radius: float = 34.0

    # chase / melee
    chase_speed: float = 190.0
    melee_range: float = 74.0
    melee_windup: float = 0.45
    melee_active: float = 0.14
    melee_recovery: float = 0.35
    melee_damage: float = 18.0
    melee_arc_deg: float = 110.0
    retreat_patience: float = 2.0

    # ranged
    ranged_speed: float = 150.0
    preferred_range: float = 320.0
    range_band: float = 60.0
    projectile_speed: float = 340.0
    projectile_damage: float = 11.0
    projectile_radius: float = 7.0
    volley_count: int = 3
    volley_spread_deg: float = 14.0
    fire_interval: float = 1.10
    fire_windup: float = 0.30
    pressure_exit_range: float = 130.0
    pressure_exit_time: float = 1.5

    # shield / counter
    shield_speed: float = 90.0
    shield_damage_mult: float = 0.25
    shield_hold: float = 1.30
    shield_drop_vulnerable: float = 0.55
    counter_window: float = 0.45
    counter_damage: float = 22.0
    shield_reflect_mult: float = 0.0
    shield_break_threshold: float = 45.0

    # slam
    slam_windup: float = 0.85
    slam_active: float = 0.18
    slam_recovery: float = 0.60
    slam_radius: float = 165.0
    slam_damage: float = 26.0
    slam_cooldown: float = 4.0
    slam_knockback: float = 260.0

    # general
    mode_min_dwell: float = 0.90
    telegraph_min: float = 0.30  # set from feel.telegraph_min_duration
    reposition_time: float = 0.45
    enrage_hp_frac: float = 0.30
    enrage_speed_mult: float = 1.18
    enrage_interval_mult: float = 0.80
    intro_time: float = 1.10

    @classmethod
    def from_config(cls, boss_cfg) -> BossStats:
        g = boss_cfg
        chase = g.get("chase", {}) or {}
        ranged = g.get("ranged", {}) or {}
        shield = g.get("shield", {}) or {}
        slam = g.get("slam", {}) or {}
        general = g.get("general", {}) or {}
        d = cls
        return cls(
            name=g.get("name", d.name),
            max_hp=g.get("max_hp", d.max_hp),
            radius=g.get("radius", d.radius),
            chase_speed=chase.get("speed", d.chase_speed),
            melee_range=chase.get("melee_range", d.melee_range),
            melee_windup=chase.get("windup", d.melee_windup),
            melee_active=chase.get("active", d.melee_active),
            melee_recovery=chase.get("recovery", d.melee_recovery),
            melee_damage=chase.get("damage", d.melee_damage),
            melee_arc_deg=chase.get("arc_deg", d.melee_arc_deg),
            retreat_patience=chase.get("retreat_patience", d.retreat_patience),
            ranged_speed=ranged.get("speed", d.ranged_speed),
            preferred_range=ranged.get("preferred_range", d.preferred_range),
            range_band=ranged.get("range_band_px", d.range_band),
            projectile_speed=ranged.get("projectile_speed", d.projectile_speed),
            projectile_damage=ranged.get("projectile_damage", d.projectile_damage),
            projectile_radius=ranged.get("projectile_radius", d.projectile_radius),
            volley_count=ranged.get("volley_count", d.volley_count),
            volley_spread_deg=ranged.get("volley_spread_deg", d.volley_spread_deg),
            fire_interval=ranged.get("fire_interval", d.fire_interval),
            fire_windup=ranged.get("fire_windup", d.fire_windup),
            pressure_exit_range=ranged.get("pressure_exit_range", d.pressure_exit_range),
            pressure_exit_time=ranged.get("pressure_exit_time", d.pressure_exit_time),
            shield_speed=shield.get("speed", d.shield_speed),
            shield_damage_mult=shield.get("damage_mult", d.shield_damage_mult),
            shield_hold=shield.get("hold", d.shield_hold),
            shield_drop_vulnerable=shield.get("drop_vulnerable", d.shield_drop_vulnerable),
            counter_window=shield.get("counter_window", d.counter_window),
            counter_damage=shield.get("counter_damage", d.counter_damage),
            shield_reflect_mult=shield.get("reflect_damage_mult", d.shield_reflect_mult),
            shield_break_threshold=shield.get("break_threshold", d.shield_break_threshold),
            slam_windup=slam.get("windup", d.slam_windup),
            slam_active=slam.get("active", d.slam_active),
            slam_recovery=slam.get("recovery", d.slam_recovery),
            slam_radius=slam.get("radius", d.slam_radius),
            slam_damage=slam.get("damage", d.slam_damage),
            slam_cooldown=slam.get("cooldown", d.slam_cooldown),
            slam_knockback=slam.get("knockback", d.slam_knockback),
            mode_min_dwell=general.get("mode_min_dwell", d.mode_min_dwell),
            reposition_time=general.get("reposition_time", d.reposition_time),
            enrage_hp_frac=general.get("enrage_hp_frac", d.enrage_hp_frac),
            enrage_speed_mult=general.get("enrage_speed_mult", d.enrage_speed_mult),
            enrage_interval_mult=general.get("enrage_interval_mult", d.enrage_interval_mult),
            intro_time=general.get("intro_time", d.intro_time),
        )


class Boss:
    """Boss body + mode host.

    Layout of a mode's life: the *mode object* (see ``combat/boss_modes.py``) holds the
    behaviour; this class holds the shared state modes are allowed to touch — timers,
    position, telegraph, and the shield multiplier.
    """

    def __init__(self, pos: Vec2, arena: Arena, stats: BossStats | None = None) -> None:
        self.stats = stats or BossStats()
        self.arena = arena
        self.pos: Vec2 = pos
        self.vel: Vec2 = (0.0, 0.0)
        self.hp: float = self.stats.max_hp
        self.mode: BossMode = BossMode.REPOSITION
        self.mode_elapsed: float = 0.0
        self.telegraph_t: float = 0.0
        self.telegraph_total: float = 0.0
        self.slam_cd: float = 0.0
        self.shield_hp_mult: float = 1.0
        self.shield_blocked: float = 0.0
        self.vulnerable_t: float = 0.0
        self.facing: Vec2 = (0.0, 1.0)
        self.pending_switch: BossMode | None = None
        self.switch_count: int = 0
        self.min_next_windup: float = 0.0
        self.next_windup_required: bool = True

    # --- mode control -------------------------------------------------------
    def set_mode(self, mode: BossMode, reason: str = "") -> bool:
        """Change mode if the rules allow it. Returns whether it happened.

        Applies, in order:
          * telegraph rule (D5): a live telegraph may not be cancelled — instead the
            remaining wind-up is *restored* to a full one, so the player never loses
            warning time.
          * dwell rule: a mode must live ``mode_min_dwell`` seconds.
        """
        if mode == self.mode:
            return False
        if not self.can_switch():
            return False
        if self.telegraph_t > 0.0:
            # D5: the old tell is abandoned, but the boss must pay a full wind-up
            # before it can damage anyone again. Never a shortened warning.
            self.min_next_windup = self.stats.telegraph_min
        self.mode = mode
        self.mode_elapsed = 0.0
        self.telegraph_t = 0.0
        self.telegraph_total = 0.0
        self.switch_count += 1
        return True

    def can_switch(self) -> bool:
        """Dwell + recovery rules. The policy layer should ask before deciding."""
        return self.mode_elapsed >= self.stats.mode_min_dwell

    def force_mode(self, mode: BossMode) -> None:
        """Bypass rules — used at fight start and by tests."""
        self.mode = mode
        self.mode_elapsed = 0.0
        self.telegraph_t = 0.0
        self.telegraph_total = 0.0

    def tick_timers(self, dt: float) -> None:
        """Advance the shared timers a mode is allowed to read/write."""
        self.mode_elapsed += dt
        self.slam_cd = max(0.0, self.slam_cd - dt)
        self.vulnerable_t = max(0.0, self.vulnerable_t - dt)
        if self.telegraph_t > 0.0:
            self.telegraph_t = max(0.0, self.telegraph_t - dt)

    # --- movement helpers (called by modes) --------------------------------
    def _speed(self, base: float) -> float:
        """Apply the enrage multiplier once the boss is nearly dead."""
        if self.hp_frac <= self.stats.enrage_hp_frac:
            return base * self.stats.enrage_speed_mult
        return base

    def move_toward(self, target: Vec2, speed: float, dt: float) -> None:
        aim = normalize((target[0] - self.pos[0], target[1] - self.pos[1]), (0.0, 0.0))
        self.facing = aim if aim != (0.0, 0.0) else self.facing
        self.vel = (aim[0] * self._speed(speed), aim[1] * self._speed(speed))
        self.pos = self.arena.resolve_move(self.pos, self.vel, dt, self.stats.radius)

    def move_away_from(self, target: Vec2, speed: float, dt: float) -> None:
        aim = normalize((self.pos[0] - target[0], self.pos[1] - target[1]), (0.0, 0.0))
        self.facing = (-aim[0], -aim[1]) if aim != (0.0, 0.0) else self.facing
        self.vel = (aim[0] * self._speed(speed), aim[1] * self._speed(speed))
        self.pos = self.arena.resolve_move(self.pos, self.vel, dt, self.stats.radius)

    def strafe(self, around: Vec2, speed: float, dt: float, direction: int = 1) -> None:
        """Circle-strafe at a constant radius — used by RANGED inside its band."""
        to_player = normalize((around[0] - self.pos[0], around[1] - self.pos[1]), (1.0, 0.0))
        perp = (-to_player[1] * direction, to_player[0] * direction)
        self.facing = to_player
        self.vel = (perp[0] * self._speed(speed), perp[1] * self._speed(speed))
        self.pos = self.arena.resolve_move(self.pos, self.vel, dt, self.stats.radius)

    def halt(self) -> None:
        self.vel = (0.0, 0.0)

    # --- telegraph ----------------------------------------------------------
    def start_telegraph(self, duration: float) -> None:
        """Begin (or restart) a wind-up.

        Always at least ``telegraph_min`` long, and after a mode switch it must be a
        full fresh one — that is the fairness contract in one line.
        """
        duration = max(duration, self.stats.telegraph_min, self.min_next_windup)
        self.min_next_windup = 0.0
        self.telegraph_total = duration
        self.telegraph_t = duration

    @property
    def telegraph_active(self) -> bool:
        return self.telegraph_t > 0.0

    @property
    def telegraph_frac(self) -> float:
        """0 at the start of a wind-up, 1 at the moment it fires. Renderers ease this."""
        if self.telegraph_total <= 0.0:
            return 0.0
        return 1.0 - (self.telegraph_t / self.telegraph_total)

    # --- damage in ----------------------------------------------------------
    def apply_damage(self, amount: float, source: str = "") -> float:
        """Apply damage, honouring the shield. Returns damage actually taken.

        The return value is the honest "damage landed" number that the learning reward
        is built from, so shielded hits must report the reduced amount.
        """
        if amount <= 0 or not self.is_alive:
            return 0.0
        scaled = amount * self.shield_hp_mult
        if self.vulnerable_t > 0.0:
            scaled *= 2.0  # punish window: real, exploitable reward
        taken = min(scaled, self.hp)
        self.hp -= taken
        if self.mode == BossMode.SHIELD and self.shield_hp_mult < 1.0:
            self.shield_blocked += amount - taken
        return taken

    def reset(self, pos: Vec2) -> None:
        self.pos = pos
        self.vel = (0.0, 0.0)
        self.hp = self.stats.max_hp
        self.mode = BossMode.REPOSITION
        self.mode_elapsed = 0.0
        self.telegraph_t = self.telegraph_total = 0.0
        self.min_next_windup = 0.0
        self.slam_cd = self.vulnerable_t = self.shield_blocked = 0.0
        self.shield_hp_mult = 1.0
        self.switch_count = 0
        self.next_windup_required = True

    # --- readouts -----------------------------------------------------------
    @property
    def is_alive(self) -> bool:
        return self.hp > 0.0

    @property
    def hp_frac(self) -> float:
        return self.hp / self.stats.max_hp if self.stats.max_hp > 0 else 0.0

    @property
    def phase(self) -> int:
        """1 (100-66%), 2 (66-33%), 3 (33-0%) — HUD flavour and Q-learning state."""
        frac = self.hp_frac
        if frac > 0.66:
            return 1
        if frac > 0.33:
            return 2
        return 3

    @property
    def is_vulnerable(self) -> bool:
        return self.vulnerable_t > 0.0

    @property
    def is_shielded(self) -> bool:
        return self.mode == BossMode.SHIELD and self.shield_hp_mult < 1.0

    def snapshot(self) -> BossSnapshot:
        return BossSnapshot(
            pos=self.pos,
            vel=self.vel,
            hp=self.hp,
            max_hp=self.stats.max_hp,
            mode=self.mode,
            mode_elapsed=self.mode_elapsed,
            telegraph_active=self.telegraph_active,
            telegraph_remaining=self.telegraph_t,
            telegraph_fraction=self.telegraph_frac,
            is_vulnerable=self.is_vulnerable,
        )
