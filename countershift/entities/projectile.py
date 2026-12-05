"""Projectiles: the boss's ranged pressure and (optionally) player attacks later.

WHY THIS EXISTS
    Projectiles are the main thing a "kiter" or "camper" player has to react to, so
    they are a first-class mechanism with their own pooling and hit-testing. They are
    also the cheapest way to visualise telegraph -> threat -> dodge -> reward.

DESIGN
    * Fixed-capacity pool, no per-shot allocation (thousands of projectiles across a
      headless sweep; GC pauses would wreck the timing).
    * Movement is straight-line with optional homing weight, resolved with swept
      circle-vs-circle so fast projectiles never tunnel through the player.
    * Ownership flag drives friendly-fire rules and which HUD layer tints them.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass

from countershift.core.types import ProjectileSnapshot, Vec2


@dataclass
class Projectile:
    pos: Vec2
    vel: Vec2
    radius: float
    damage: float
    friendly: bool          # True = player-owned, False = boss-owned
    ttl: float
    homing: float = 0.0     # 0 = straight line, 1 = hard homing (v1: 0)
    alive: bool = True


class ProjectilePool:
    """Fixed-size pool + update/hit-test.

    TODO(build):
        * ``spawn(pos, vel, radius, damage, friendly, ttl) -> Projectile | None``
          returns None (and is silently dropped) when the pool is exhausted; that
          drop event must be counted — it means the config budget is wrong.
        * ``update(dt, arena)`` -> integrate, expire, kill on walls.
        * ``hits(target_pos, target_radius) -> list[Projectile]`` -> swept tests.
        * ``snapshots() -> tuple[ProjectileSnapshot, ...]`` for the renderer + telemetry.
    """

    def __init__(self, capacity: int = 256) -> None:
        self.capacity = capacity

    def spawn(self, pos: Vec2, vel: Vec2, radius: float, damage: float,
              friendly: bool, ttl: float = 4.0) -> Projectile | None:
        raise NotImplementedError

    def update(self, dt: float, arena: "Arena") -> None:  # noqa: F821
        raise NotImplementedError

    def clear(self) -> None:
        raise NotImplementedError

    def __len__(self) -> int:
        raise NotImplementedError
