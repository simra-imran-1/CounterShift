"""Arena geometry, walls, and spatial queries.

WHY THIS EXISTS
    Distance-to-boss is a core AI feature, so geometry must be correct, cheap, and
    shared. This module also owns "can the boss reach the player here?" and the slide
    resolution that stops entities sticking to walls.

    Arena is a single rectangular room (the proposal's "single arena"). Every query is
    written so obstacles can be added later without changing call sites.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from countershift.core.types import Vec2


@dataclass(frozen=True, slots=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def center(self) -> Vec2:
        return (self.x + self.w * 0.5, self.y + self.h * 0.5)

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    def contains(self, p: Vec2, margin: float = 0.0) -> bool:
        return (
            self.x + margin <= p[0] <= self.right - margin
            and self.y + margin <= p[1] <= self.bottom - margin
        )

    def clamp(self, p: Vec2, radius: float = 0.0) -> Vec2:
        """Clamp a point inside the rect, keeping ``radius`` clear of the walls."""
        lo_x, hi_x = self.x + radius, self.right - radius
        lo_y, hi_y = self.y + radius, self.bottom - radius
        if lo_x > hi_x:  # radius larger than the room: just centre it
            lo_x = hi_x = (self.x + self.right) * 0.5
        if lo_y > hi_y:
            lo_y = hi_y = (self.y + self.bottom) * 0.5
        return (min(max(p[0], lo_x), hi_x), min(max(p[1], lo_y), hi_y))


class Arena:
    """The play space: bounds, obstacles, and geometry helpers."""

    def __init__(self, width: float, height: float, obstacles: list[Rect] | None = None) -> None:
        if width <= 0 or height <= 0:
            raise ValueError(f"arena must have positive size, got {width}x{height}")
        self.bounds = Rect(0.0, 0.0, width, height)
        self.obstacles = obstacles or []

    # --- sizing -------------------------------------------------------------
    @classmethod
    def from_config(cls, arena_cfg) -> Arena:
        """Build from a config section (``cfg.section("arena")``)."""
        obstacles = [
            Rect(*(o["x"], o["y"], o["w"], o["h"])) for o in arena_cfg.get("obstacles", []) or []
        ]
        return cls(float(arena_cfg.require("width")), float(arena_cfg.require("height")), obstacles)

    @property
    def width(self) -> float:
        return self.bounds.w

    @property
    def height(self) -> float:
        return self.bounds.h

    @property
    def center(self) -> Vec2:
        return self.bounds.center

    @property
    def diagonal(self) -> float:
        return math.hypot(self.width, self.height)

    # --- movement -----------------------------------------------------------
    def resolve_move(self, pos: Vec2, vel: Vec2, dt: float, radius: float) -> Vec2:
        """Slide-along-wall movement (axis-separated, no tunnelling).

        Moving each axis separately and clamping after each is what produces the
        "slide along the wall instead of sticking" feel: if the x term is blocked by a
        wall, the y term still moves the entity.
        """
        new_x = pos[0] + vel[0] * dt
        new_y = pos[1] + vel[1] * dt
        current = self.bounds.clamp(pos, radius)
        x_candidate = self.bounds.clamp((new_x, current[1]), radius)
        x_candidate = (
            self._resolve_axis(current[0], x_candidate[0], current[1], radius, axis=0),
            current[1],
        )
        y_candidate = self.bounds.clamp((x_candidate[0], new_y), radius)
        y_candidate = (
            x_candidate[0],
            self._resolve_axis(current[1], y_candidate[1], x_candidate[0], radius, axis=1),
        )
        return y_candidate

    def _resolve_axis(
        self, start: float, end: float, fixed: float, radius: float, *, axis: int
    ) -> float:
        """Stop an axis move at the first expanded obstacle, avoiding tunnelling."""
        result = end
        for obstacle in self.obstacles:
            expanded = Rect(
                obstacle.x - radius,
                obstacle.y - radius,
                obstacle.w + 2 * radius,
                obstacle.h + 2 * radius,
            )
            if axis == 0:
                crosses = expanded.y <= fixed <= expanded.bottom
                if not crosses:
                    continue
                if end > start and start <= expanded.x <= end:
                    result = min(result, expanded.x)
                elif end < start and start >= expanded.right >= end:
                    result = max(result, expanded.right)
            else:
                crosses = expanded.x <= fixed <= expanded.right
                if not crosses:
                    continue
                if end > start and start <= expanded.y <= end:
                    result = min(result, expanded.y)
                elif end < start and start >= expanded.bottom >= end:
                    result = max(result, expanded.bottom)
        return result

    def _hits_obstacle(self, p: Vec2, radius: float) -> bool:
        return any(
            Rect(o.x - radius, o.y - radius, o.w + 2 * radius, o.h + 2 * radius).contains(p)
            for o in self.obstacles
        )

    def clamp_point(self, p: Vec2, radius: float = 0.0) -> Vec2:
        return self.bounds.clamp(p, radius)

    # --- queries ------------------------------------------------------------
    @staticmethod
    def distance(a: Vec2, b: Vec2) -> float:
        return math.hypot(b[0] - a[0], b[1] - a[1])

    @staticmethod
    def direction(a: Vec2, b: Vec2) -> Vec2:
        """Unit vector a -> b (returns (1,0) when degenerate)."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        mag = math.hypot(dx, dy)
        if mag <= 1e-9:
            return (1.0, 0.0)
        return (dx / mag, dy / mag)

    def has_line_of_sight(self, a: Vec2, b: Vec2) -> bool:
        """Ray vs. obstacles. Always True while there are no obstacles."""
        if not self.obstacles:
            return True
        return all(not self._segment_hits_rect(a, b, rect) for rect in self.obstacles)

    @staticmethod
    def _segment_hits_rect(a: Vec2, b: Vec2, rect: Rect) -> bool:
        """Liang-Barsky: does segment a->b intersect the rect?"""
        x0, y0 = a
        dx, dy = b[0] - a[0], b[1] - a[1]
        t0, t1 = 0.0, 1.0
        for p, q in (
            (-dx, x0 - rect.x),
            (dx, rect.right - x0),
            (-dy, y0 - rect.y),
            (dy, rect.bottom - y0),
        ):
            if abs(p) < 1e-12:
                if q < 0:
                    return False
                continue
            t = q / p
            if p < 0:
                if t > t1:
                    return False
                t0 = max(t0, t)
            else:
                if t < t0:
                    return False
                t1 = min(t1, t)
        return t0 <= t1

    def nearest_edge_point(self, p: Vec2, toward: Vec2) -> Vec2:
        """Where a cornered entity is likely to flee.

        Used by slam targeting and by the camper bot's anchor choice: walk from ``p``
        in direction ``toward`` until the wall, and return that point.
        """
        dx, dy = toward[0], toward[1]
        mag = math.hypot(dx, dy)
        if mag <= 1e-9:
            return p
        dx, dy = dx / mag, dy / mag
        candidates: list[float] = []
        if abs(dx) > 1e-9:
            candidates.append((self.width - p[0]) / dx if dx > 0 else -p[0] / dx)
        if abs(dy) > 1e-9:
            candidates.append((self.height - p[1]) / dy if dy > 0 else -p[1] / dy)
        if not candidates:
            return p
        t = max(0.0, min(candidates))
        return self.bounds.clamp((p[0] + dx * t, p[1] + dy * t))

    def __repr__(self) -> str:
        return f"Arena({self.width:g}x{self.height:g}, obstacles={len(self.obstacles)})"
