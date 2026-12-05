"""Arena geometry, walls, and spatial queries.

WHY THIS EXISTS
    Distance-to-boss is a *core AI feature*, so geometry must be correct, cheap, and
    shared. This module also owns "can the boss reach the player here?" and LOS checks
    used by the ranged mode and by the kiter bot.

    Arena is a single rectangular room (proposal: "single arena"). Later we may add
    convex pillars; every query below is written so obstacles can be added without
    changing call sites.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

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
        raise NotImplementedError

    def contains(self, p: Vec2, margin: float = 0.0) -> bool:
        raise NotImplementedError

    def clamp(self, p: Vec2, radius: float = 0.0) -> Vec2:
        """Clamp a point inside the rect, keeping ``radius`` clear of the walls."""
        raise NotImplementedError


class Arena:
    """The play space: bounds, obstacles, and geometry helpers.

    TODO(build):
        * ``bounds: Rect`` from config (default 960x600 fixed logical resolution).
        * ``obstacles: list[Rect]`` (empty for v1, but the API exists).
        * geometric helpers are pure functions -> trivially unit-testable.
    """

    def __init__(self, width: float, height: float,
                 obstacles: list[Rect] | None = None) -> None:
        self.bounds = Rect(0.0, 0.0, width, height)
        self.obstacles = obstacles or []

    # --- movement -----------------------------------------------------------
    def resolve_move(self, pos: Vec2, vel: Vec2, dt: float, radius: float) -> Vec2:
        """Slide-along-wall movement resolution (axis-separated, no tunnelling).

        TODO(build): move x, clamp; move y, clamp; then push out of any obstacle.
        """
        raise NotImplementedError

    # --- queries ------------------------------------------------------------
    @staticmethod
    def distance(a: Vec2, b: Vec2) -> float:
        raise NotImplementedError

    @staticmethod
    def direction(a: Vec2, b: Vec2) -> Vec2:
        """Unit vector a -> b (returns (1,0) when degenerate)."""
        raise NotImplementedError

    def has_line_of_sight(self, a: Vec2, b: Vec2) -> bool:
        """Ray vs. obstacles. Always True in v1 (no obstacles)."""
        raise NotImplementedError

    def nearest_edge_point(self, p: Vec2, toward: Vec2) -> Vec2:
        """Where a cornered player is likely to flee — used by slam/telegraph AI."""
        raise NotImplementedError
