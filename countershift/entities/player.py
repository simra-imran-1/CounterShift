"""The player entity: movement, attack, dodge, health.

WHY THIS EXISTS
    The player is the *observed system*. Every AI feature (attack rate, dodge rate,
    mean distance, idle ratio) is derived from what this entity does, so its state must
    be exposed in a clean, loggable snapshot — and its mechanics must be identical for
    a human and for every bot, or the classifier learns the wrong thing.

MECHANICS (v1 target)
    * Move: WASD, speed ~220 px/s, instant direction (no momentum) for crisp feel.
    * Attack: short-range melee arc / short lunge, ~0.35 s cooldown, ~12 dmg.
    * Dodge: ~0.18 s i-frames + dash, ~1.2 s cooldown. This is the skill expression.
    * Health: 100 HP, no regen. Optional "heal pickups" are OUT of v1 scope.

DESIGN RULES
    * No rendering, no pygame, no input reading — only ``Intent`` in, ``PlayerSnapshot`` out.
    * Every damage source goes through ``apply_damage`` so i-frames/shields are honoured
      in exactly one place.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from countershift.core.types import Action, PlayerSnapshot, Vec2
from countershift.entities.intent import Intent


@dataclass
class PlayerStats:
    """Tunables; filled from ``config.player`` at spawn. Units: px/s, seconds, hp."""

    max_hp: float = 100.0
    move_speed: float = 220.0
    radius: float = 14.0
    attack_range: float = 52.0
    attack_arc_deg: float = 90.0
    attack_damage: float = 12.0
    attack_cooldown: float = 0.35
    attack_windup: float = 0.06        # tiny, so attacks feel responsive
    attack_active: float = 0.10
    dodge_speed: float = 620.0
    dodge_duration: float = 0.18
    dodge_cooldown: float = 1.20
    dodge_iframes: float = 0.18
    invuln_after_hit: float = 0.25     # brief mercy window


class Player:
    """Player entity. Pure simulation, driven by Intents.

    TODO(build) — the state machine is deliberately small:
        IDLE -> MOVING -> ATTACKING (windup -> active -> recovery)
                       -> DODGING  (dash, iframes) -> cooldown
    """

    def __init__(self, pos: Vec2, stats: PlayerStats | None = None) -> None:
        self.stats = stats or PlayerStats()
        self.pos: Vec2 = pos
        self.vel: Vec2 = (0.0, 0.0)
        self.facing: Vec2 = (1.0, 0.0)
        self.hp: float = self.stats.max_hp
        self.attack_cd: float = 0.0
        self.dodge_cd: float = 0.0
        self.dodge_t: float = 0.0
        self.invuln_t: float = 0.0
        self.last_action: Action = Action.IDLE

    # --- main loop ----------------------------------------------------------
    def update(self, intent: Intent, dt: float, world: "WorldSnapshot") -> None:  # noqa: F821
        """Advance one fixed step.

        Order matters and must stay stable:
            1. tick cooldowns / timers
            2. resolve dodge (dash overrides normal movement while active)
            3. resolve movement, clamp to arena
            4. resolve attack (edge-triggered, respects cooldown + not-while-dodging)
            5. update ``last_action`` + facing (needed by the telemetry window)
        """
        raise NotImplementedError("Player.update")

    # --- events out ---------------------------------------------------------
    @property
    def is_dodging(self) -> bool:
        raise NotImplementedError

    @property
    def is_invulnerable(self) -> bool:
        raise NotImplementedError

    def can_attack(self) -> bool:
        raise NotImplementedError

    def can_dodge(self) -> bool:
        raise NotImplementedError

    # --- damage in ----------------------------------------------------------
    def apply_damage(self, amount: float, source: str) -> float:
        """Return damage actually taken (0 if i-framed / dodging). Emits PLAYER_DAMAGED."""
        raise NotImplementedError

    def heal(self, amount: float) -> None:
        raise NotImplementedError

    def snapshot(self) -> PlayerSnapshot:
        raise NotImplementedError
