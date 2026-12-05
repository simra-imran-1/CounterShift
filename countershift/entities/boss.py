"""The boss entity: stats, phase state, and the FSM *host*.

WHY THIS EXISTS
    This file is deliberately dumb about AI. It owns health, physics, and *which mode
    is currently active*, and exposes an API each mode implementation calls. The smart
    part (which mode to choose) lives in ``countershift.policy``. Keeping them apart is
    the whole architecture: swap the policy, keep the body.

DESIGN
    BossMode implementations live in ``countershift.combat.boss_modes`` and are
    registered in a ``BossModeRegistry``. A mode is a small state machine:

        enter(boss, world) -> on_enter hook
        tick(boss, world, dt) -> emits attacks / movement / telegraphs
        exit(boss, world) -> cleanup hook

    ``Boss.set_mode(new_mode)`` enforces: minimum dwell time, no instant re-entry
    after a whiffed slam, and always passes through REPOSITION after a committed mode
    (so the fight reads as intentional rather than twitchy). Those rules are what make
    adaptation *feel* fair — see docs/05_visuals_and_feel.md.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass

from countershift.core.types import BossMode, BossSnapshot, Vec2


@dataclass
class BossStats:
    """Tunables; filled from ``config.boss``. Units: px/s, seconds, hp, degrees."""

    max_hp: float = 600.0
    radius: float = 34.0

    # --- chase / melee ---
    chase_speed: float = 190.0
    melee_range: float = 74.0
    melee_windup: float = 0.45       # telegraph: the player MUST see this coming
    melee_active: float = 0.14
    melee_recovery: float = 0.35
    melee_damage: float = 18.0
    melee_arc_deg: float = 110.0

    # --- ranged ---
    ranged_speed: float = 150.0
    preferred_range: float = 320.0    # it kites to keep this distance
    projectile_speed: float = 340.0
    projectile_damage: float = 11.0
    projectile_radius: float = 7.0
    volley_count: int = 3
    volley_spread_deg: float = 14.0
    fire_interval: float = 1.10
    fire_windup: float = 0.30

    # --- shield / counter ---
    shield_speed: float = 90.0
    shield_damage_mult: float = 0.25   # incoming damage while shielded
    shield_hold: float = 1.30          # block window
    shield_drop_vulnerable: float = 0.55   # punish window after it drops
    counter_window: float = 0.45       # riposte after a blocked hit
    counter_damage: float = 22.0
    shield_reflect_chance: float = 0.0

    # --- area slam ---
    slam_windup: float = 0.85          # long, loud, dodgeable
    slam_active: float = 0.18
    slam_recovery: float = 0.60
    slam_radius: float = 165.0
    slam_damage: float = 26.0
    slam_cooldown: float = 4.0
    slam_knockback: float = 260.0

    # --- general ---
    mode_min_dwell: float = 0.9        # don't flip modes faster than this
    reposition_time: float = 0.45
    enrage_hp_frac: float = 0.30       # below this, speeds/intervals scale
    enrage_speed_mult: float = 1.18
    enrage_interval_mult: float = 0.80


class Boss:
    """Boss body + mode host.

    TODO(build):
        * ``set_mode(mode, reason)`` -> validates against dwell rules, calls mode exit/enter,
          emits MODE_SWITCH, returns whether the switch happened.
        * ``update(world, dt)`` -> delegates to the active mode + ticks shared timers.
        * ``apply_damage(amount, source)`` -> routes through shield if active, returns
          actual damage (this return value IS the RL reward signal).
        * ``phase`` property -> 1 (100-66%), 2 (66-33%), 3 (33-0%) for HUD flavour and
          for the Q-learning "boss health bracket" state variable.
    """

    def __init__(self, pos: Vec2, stats: BossStats | None = None) -> None:
        self.stats = stats or BossStats()
        self.pos: Vec2 = pos
        self.vel: Vec2 = (0.0, 0.0)
        self.hp: float = self.stats.max_hp
        self.mode: BossMode = BossMode.REPOSITION
        self.mode_elapsed: float = 0.0
        self.telegraph_t: float = 0.0
        self.slam_cd: float = 0.0
        self.shield_hp_mult: float = 1.0

    # --- mode control -------------------------------------------------------
    def set_mode(self, mode: BossMode, reason: str = "") -> bool:
        raise NotImplementedError("Boss.set_mode")

    def can_switch(self) -> bool:
        """Dwell + recovery rules. The policy layer should ASK before deciding."""
        raise NotImplementedError

    def force_mode(self, mode: BossMode) -> None:
        """Bypass rules — used at fight start and by tests."""
        raise NotImplementedError

    # --- loop ---------------------------------------------------------------
    def update(self, world: "WorldSnapshot", dt: float) -> None:  # noqa: F821
        raise NotImplementedError("Boss.update")

    # --- combat api (called by modes) --------------------------------------
    def move_toward(self, target: Vec2, speed: float, dt: float) -> None:
        raise NotImplementedError

    def move_away_from(self, target: Vec2, speed: float, dt: float) -> None:
        raise NotImplementedError

    def start_telegraph(self, duration: float) -> None:
        raise NotImplementedError

    def apply_damage(self, amount: float, source: str) -> float:
        raise NotImplementedError

    # --- readouts -----------------------------------------------------------
    @property
    def hp_frac(self) -> float:
        raise NotImplementedError

    @property
    def phase(self) -> int:
        raise NotImplementedError

    @property
    def is_vulnerable(self) -> bool:
        raise NotImplementedError

    def snapshot(self) -> BossSnapshot:
        raise NotImplementedError
