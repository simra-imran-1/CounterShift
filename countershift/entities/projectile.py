"""Projectiles: the boss's ranged pressure.

WHY THIS EXISTS
    Projectiles are the main thing a "kiter" or "camper" player has to react to, so they
    are a first-class mechanism with their own pooling and swept hit-testing.

DESIGN
    * Fixed-capacity pool, no per-shot allocation (thousands of projectiles across a
      headless sweep; GC pauses would wreck the timing).
    * Straight-line motion (``homing`` reserved for later), swept segment-vs-circle so a
      fast projectile never tunnels through the player.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from countershift.core.arena import Arena
from countershift.core.types import ProjectileSnapshot, Vec2


@dataclass
class Projectile:
    pos: Vec2
    vel: Vec2
    radius: float
    damage: float
    friendly: bool          # True = player-owned, False = boss-owned
    ttl: float
    homing: float = 0.0
    alive: bool = True
    prev_pos: Vec2 = (0.0, 0.0)


class ProjectilePool:
    """Fixed-size pool + update/hit-test."""

    def __init__(self, capacity: int = 256) -> None:
        self.capacity = capacity
        self._items: list[Projectile] = []
        self.dropped = 0

    # --- lifecycle ----------------------------------------------------------
    def spawn(self, pos: Vec2, vel: Vec2, radius: float, damage: float,
              friendly: bool, ttl: float = 4.0) -> Projectile | None:
        """Add a projectile. Returns None (and counts a drop) when the pool is full."""
        if len(self._items) >= self.capacity:
            self.dropped += 1
            return None
        p = Projectile(pos=pos, vel=vel, radius=radius, damage=damage,
                       friendly=friendly, ttl=ttl, prev_pos=pos)
        self._items.append(p)
        return p

    def update(self, dt: float, arena: Arena) -> None:
        """Integrate, expire, and kill on walls."""
        survivors: list[Projectile] = []
        for p in self._items:
            if not p.alive:
                continue
            p.prev_pos = p.pos
            p.pos = (p.pos[0] + p.vel[0] * dt, p.pos[1] + p.vel[1] * dt)
            p.ttl -= dt
            if p.ttl <= 0.0:
                continue
            if not arena.bounds.contains(p.pos, margin=p.radius):
                continue
            survivors.append(p)
        self._items = survivors

    def clear(self) -> None:
        self._items.clear()
        self.dropped = 0

    def kill(self, projectile: Projectile) -> None:
        projectile.alive = False

    # --- queries ------------------------------------------------------------
    def hits(self, target_pos: Vec2, target_radius: float) -> list[Projectile]:
        """Swept test against one circle. Removes and returns everything that connects.

        Sweeping matters: at 340 px/s and 60 fps a projectile moves ~5.7 px per tick,
        which is small, but a slam-knockback or a slow frame can make it much larger.
        """
        connected: list[Projectile] = []
        remaining: list[Projectile] = []
        for p in self._items:
            if _segment_hits_circle(p.prev_pos, p.pos, target_pos,
                                    target_radius + p.radius):
                connected.append(p)
            else:
                remaining.append(p)
        if connected:
            self._items = remaining
        return connected

    def items(self) -> tuple[Projectile, ...]:
        return tuple(self._items)

    def snapshots(self) -> tuple[ProjectileSnapshot, ...]:
        return tuple(
            ProjectileSnapshot(pos=p.pos, vel=p.vel, radius=p.radius,
                               friendly=p.friendly, lethal=p.damage > 0)
            for p in self._items
        )

    def __len__(self) -> int:
        return len(self._items)


def _segment_hits_circle(a: Vec2, b: Vec2, center: Vec2, radius: float) -> bool:
    """Distance from a point to the segment a-b, compared against ``radius``."""
    ax, ay = a
    bx, by = b
    cx, cy = center
    dx, dy = bx - ax, by - ay
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq <= 1e-12:
        return math.hypot(cx - ax, cy - ay) <= radius
    t = ((cx - ax) * dx + (cy - ay) * dy) / seg_len_sq
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    px, py = ax + dx * t, ay + dy * t
    return math.hypot(cx - px, cy - py) <= radius
