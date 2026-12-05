"""Hit detection, damage application, and the fight outcome check.

WHY THIS EXISTS
    One place where "did it hit?" and "how much landed?" are answered, so that:
      * i-frames, dodges and shields are honoured consistently,
      * every point of damage produces exactly one event (the reward signal and the
        telemetry both depend on there being no double-counting),
      * the boss's ``apply_damage`` return value is the honest number the learning
        reward is built from.

    RULE: no other module writes to ``.hp``. Ever.
"""

from __future__ import annotations

import math

from countershift.core.types import Vec2
from countershift.utils.geometry import angle_between, deg_to_rad


class HitResolver:
    """Pure geometry + damage routing helpers."""

    # --- geometry -----------------------------------------------------------
    @staticmethod
    def circle_overlap(a: Vec2, ar: float, b: Vec2, br: float) -> bool:
        return math.hypot(b[0] - a[0], b[1] - a[1]) <= ar + br

    @staticmethod
    def melee_arc(origin: Vec2, facing: Vec2, reach: float, arc_deg: float,
                  target_pos: Vec2, target_radius: float = 0.0) -> bool:
        """True when the target is inside reach AND inside the arc half-angle.

        The radius is added to the reach so a big boss is hittable at its edge — the
        same number the renderer draws, which is what keeps "it looked like it hit"
        from ever being a bug report.
        """
        delta = (target_pos[0] - origin[0], target_pos[1] - origin[1])
        dist = math.hypot(*delta)
        if dist > reach + target_radius:
            return False
        if dist <= 1e-9:
            return True
        half = deg_to_rad(arc_deg) * 0.5
        return angle_between(facing, delta) <= half

    @staticmethod
    def within_radius(center: Vec2, radius: float, target_pos: Vec2,
                      target_radius: float = 0.0) -> bool:
        return math.hypot(target_pos[0] - center[0], target_pos[1] - center[1]) <= \
            radius + target_radius


def separate(player_pos: Vec2, player_radius: float,
             boss_pos: Vec2, boss_radius: float, arena) -> Vec2:  # noqa: ANN001
    """Push the (lighter) player out of the boss body. Returns the player's new position.

    Without this the player can stand inside the boss, which looks broken, makes the
    melee arc ambiguous, and drives `avg_distance` to ~0 — a degenerate value for the
    classifier. The player is pushed out; the boss is immovable.
    """
    dx, dy = player_pos[0] - boss_pos[0], player_pos[1] - boss_pos[1]
    dist = math.hypot(dx, dy)
    overlap = (player_radius + boss_radius) - dist
    if overlap <= 0.0:
        return player_pos
    if dist <= 1e-9:                       # dead centre: pick a deterministic direction
        dx, dy, dist = 0.0, 1.0, 1.0
    pushed = (player_pos[0] + (dx / dist) * overlap,
              player_pos[1] + (dy / dist) * overlap)
    return arena.clamp_point(pushed, player_radius)
