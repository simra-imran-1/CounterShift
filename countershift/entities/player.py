"""The player entity: movement, attack, dodge, health.

WHY THIS EXISTS
    The player is the *observed system*. Every AI feature (attack rate, dodge rate,
    mean distance, idle ratio) is derived from what this entity does, so its state must
    be exposed in a clean, loggable snapshot — and its mechanics must be identical for
    a human and for every bot, or the classifier learns the wrong thing.

MECHANICS (v1)
    * Move: WASD, ~220 px/s, instant direction (no momentum) for crisp feel.
    * Attack: short-range melee arc, ~0.35 s cooldown, 12 dmg, tiny forward lunge.
    * Dodge: 0.18 s i-frames + dash, 1.20 s cooldown (decision D1: full i-frames).
    * Health: 100 HP, no regen.

DESIGN RULES
    * No rendering, no pygame, no input reading — ``Intent`` in, ``PlayerSnapshot`` out.
    * ``apply_damage`` is the only way hp goes down, so i-frames are honoured in exactly
      one place. Nothing outside ``combat/resolution.py`` should call it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from countershift.core.arena import Arena
from countershift.core.types import Action, PlayerSnapshot, Vec2
from countershift.entities.intent import Intent
from countershift.utils.geometry import clamp_vec, deg_to_rad, length, normalize

AttackCallback = Callable[[Vec2], None]


@dataclass
class PlayerStats:
    """Tunables; filled from ``config.player``. Units: px/s, seconds, hp."""

    max_hp: float = 100.0
    move_speed: float = 220.0
    radius: float = 14.0
    attack_range: float = 52.0
    attack_arc_deg: float = 120.0
    auto_face_deg: float = 60.0  # aim assist: within this cone, face the target
    attack_damage: float = 12.0
    attack_cooldown: float = 0.35
    attack_windup: float = 0.06
    attack_active: float = 0.10
    attack_recovery: float = 0.08
    lunge_px: float = 10.0
    dodge_speed: float = 620.0
    dodge_duration: float = 0.18
    dodge_cooldown: float = 1.20
    dodge_iframes: float = 0.18
    invuln_after_hit: float = 0.25

    @classmethod
    def from_config(cls, player_cfg) -> PlayerStats:
        """Build from the ``player`` config section (flat names, nested groups)."""
        atk = player_cfg.get("attack", {}) or {}
        dodge = player_cfg.get("dodge", {}) or {}
        return cls(
            max_hp=player_cfg.get("max_hp", cls.max_hp),
            move_speed=player_cfg.get("move_speed", cls.move_speed),
            radius=player_cfg.get("radius", cls.radius),
            attack_range=atk.get("range", cls.attack_range),
            attack_arc_deg=atk.get("arc_deg", cls.attack_arc_deg),
            auto_face_deg=atk.get("auto_face_deg", cls.auto_face_deg),
            attack_damage=atk.get("damage", cls.attack_damage),
            attack_cooldown=atk.get("cooldown", cls.attack_cooldown),
            attack_windup=atk.get("windup", cls.attack_windup),
            attack_active=atk.get("active", cls.attack_active),
            attack_recovery=atk.get("recovery", cls.attack_recovery),
            lunge_px=atk.get("lunge_px", cls.lunge_px),
            dodge_speed=dodge.get("speed", cls.dodge_speed),
            dodge_duration=dodge.get("duration", cls.dodge_duration),
            dodge_cooldown=dodge.get("cooldown", cls.dodge_cooldown),
            dodge_iframes=dodge.get("iframes", cls.dodge_iframes),
            invuln_after_hit=player_cfg.get("invuln_after_hit", cls.invuln_after_hit),
        )


class Player:
    """Player entity. Pure simulation, driven by Intents.

    Attack state machine:  IDLE -> WINDUP -> ACTIVE -> RECOVERY -> IDLE
    The active window is when a swing can connect; ``on_attack`` fires once, at the
    transition into ACTIVE, so combat resolution has a single hook.
    """

    def __init__(self, pos: Vec2, arena: Arena, stats: PlayerStats | None = None) -> None:
        self.stats = stats or PlayerStats()
        self.arena = arena
        self.pos: Vec2 = pos
        self.vel: Vec2 = (0.0, 0.0)
        self.facing: Vec2 = (1.0, 0.0)
        self.hp: float = self.stats.max_hp
        self.attack_cd: float = 0.0
        self.dodge_cd: float = 0.0
        self.dodge_t: float = 0.0
        self.invuln_t: float = 0.0
        self.attack_phase: str = "idle"  # idle | windup | active | recovery
        self.attack_t: float = 0.0
        self.last_action: Action = Action.IDLE
        self.on_attack: AttackCallback | None = None

    # --- main loop ----------------------------------------------------------
    def update(self, intent: Intent, dt: float, arena: Arena | None = None) -> None:
        """Advance one fixed step.

        Order matters and must stay stable:
            1. tick cooldowns / timers
            2. resolve dodge (the dash overrides normal movement while active)
            3. resolve movement, clamp to the arena
            4. resolve attack (edge-triggered, unless mid-attack or dodging)
            5. update ``last_action`` + facing
        """
        arena = arena or self.arena

        # 1. timers
        self.attack_cd = max(0.0, self.attack_cd - dt)
        self.dodge_cd = max(0.0, self.dodge_cd - dt)
        self.invuln_t = max(0.0, self.invuln_t - dt)

        aim = intent.aim
        if length(aim) > 1e-6:
            self.facing = normalize(aim, self.facing)

        # dodge dash (movement is overridden while it runs)
        dodging = self.dodge_t > 0.0

        # 2. dodge
        if intent.dodge_pressed and self.can_dodge():
            self.dodge_t = self.stats.dodge_duration
            self.dodge_cd = self.stats.dodge_cooldown
            self.invuln_t = max(self.invuln_t, self.stats.dodge_iframes)
            dash_dir = normalize(intent.move) if length(intent.move) > 1e-6 else self.facing
            self.vel = (dash_dir[0] * self.stats.dodge_speed, dash_dir[1] * self.stats.dodge_speed)
            self.last_action = Action.DODGE

        # 3. movement
        if self.dodge_t > 0.0:
            self.dodge_t = max(0.0, self.dodge_t - dt)
            self.pos = arena.resolve_move(self.pos, self.vel, dt, self.stats.radius)
            if self.dodge_t == 0.0:
                self.vel = (0.0, 0.0)
        else:
            move = clamp_vec(intent.move, 1.0)
            self.vel = (move[0] * self.stats.move_speed, move[1] * self.stats.move_speed)
            self.pos = arena.resolve_move(self.pos, self.vel, dt, self.stats.radius)

        # 4. attack state machine
        self._tick_attack(intent, dt, dodging)

        # 5. last action (what telemetry watches)
        if self.dodge_t > 0.0:
            self.last_action = Action.DODGE
        elif self.attack_phase != "idle":
            self.last_action = Action.ATTACK
        elif length(self.vel) > 1e-6:
            self.last_action = Action.MOVE
        else:
            self.last_action = Action.IDLE

    def _tick_attack(self, intent: Intent, dt: float, dodging: bool) -> None:
        if self.attack_phase != "idle":
            self.attack_t = max(0.0, self.attack_t - dt)
            if self.attack_t == 0.0:
                if self.attack_phase == "windup":
                    self.attack_phase = "active"
                    self.attack_t = self.stats.attack_active
                    # tiny forward lunge: reads as commitment
                    self.pos = self.arena.resolve_move(
                        self.pos,
                        (
                            self.facing[0] * self.stats.lunge_px,
                            self.facing[1] * self.stats.lunge_px,
                        ),
                        1.0,
                        self.stats.radius,
                    )
                    if self.on_attack is not None:
                        self.on_attack(self.facing)
                elif self.attack_phase == "active":
                    self.attack_phase = "recovery"
                    self.attack_t = self.stats.attack_recovery
                else:
                    self.attack_phase = "idle"
            return

        if intent.attack_pressed and self.can_attack() and not dodging:
            self.attack_phase = "windup"
            self.attack_t = self.stats.attack_windup
            self.attack_cd = self.stats.attack_cooldown

    # --- state --------------------------------------------------------------
    @property
    def is_dodging(self) -> bool:
        return self.dodge_t > 0.0

    @property
    def is_invulnerable(self) -> bool:
        return self.invuln_t > 0.0

    @property
    def is_attacking(self) -> bool:
        return self.attack_phase != "idle"

    @property
    def attack_is_live(self) -> bool:
        """True only during the window where a swing can connect."""
        return self.attack_phase == "active"

    def can_attack(self) -> bool:
        return self.attack_cd <= 0.0 and self.attack_phase == "idle"

    def can_dodge(self) -> bool:
        return self.dodge_cd <= 0.0 and not self.is_dodging

    @property
    def is_alive(self) -> bool:
        return self.hp > 0.0

    @property
    def hp_frac(self) -> float:
        return self.hp / self.stats.max_hp if self.stats.max_hp > 0 else 0.0

    def teleport(self, pos: Vec2) -> None:
        self.pos = self.arena.clamp_point(pos, self.stats.radius)

    # --- damage in ----------------------------------------------------------
    def apply_damage(self, amount: float, source: str = "") -> float:
        """Return damage actually taken (0 while i-framed). Never goes below 0 hp."""
        if amount <= 0 or not self.is_alive:
            return 0.0
        if self.is_invulnerable:
            return 0.0
        taken = min(amount, self.hp)
        self.hp -= taken
        if self.hp > 0.0:
            self.invuln_t = max(self.invuln_t, self.stats.invuln_after_hit)
        return taken

    def heal(self, amount: float) -> None:
        self.hp = min(self.stats.max_hp, self.hp + max(0.0, amount))

    def reset(self, pos: Vec2) -> None:
        self.pos = pos
        self.vel = (0.0, 0.0)
        self.hp = self.stats.max_hp
        self.attack_cd = self.dodge_cd = self.dodge_t = self.invuln_t = 0.0
        self.attack_phase, self.attack_t = "idle", 0.0
        self.last_action = Action.IDLE

    # --- readout ------------------------------------------------------------
    def snapshot(self) -> PlayerSnapshot:
        return PlayerSnapshot(
            pos=self.pos,
            vel=self.vel,
            hp=self.hp,
            max_hp=self.stats.max_hp,
            facing=self.facing,
            is_dodging=self.is_dodging,
            dodge_cd_remaining=self.dodge_cd,
            attack_cd_remaining=self.attack_cd,
            last_action=self.last_action,
        )

    def swing_arc(self) -> tuple[Vec2, float, float]:
        """(facing, reach, half-angle in radians) — used by hit resolution and render."""
        return (self.facing, self.stats.attack_range, deg_to_rad(self.stats.attack_arc_deg) * 0.5)
