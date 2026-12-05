"""Vector helpers. Pure, tiny, unit-tested — used by sim, AI, and render alike.

CONVENTIONS
    * All angles in RADIANS internally; degrees only at the config/HUD boundary.
    * No numpy here: these are called a few thousand times per fight and numpy's
      per-call overhead dominates at these sizes. Use math.
    * Degenerate inputs never raise: zero-length vectors return a documented default.

STATUS: STUB — signatures agreed, bodies pending.
"""

from __future__ import annotations

import math

from countershift.core.types import Vec2


def clamp(x: float, lo: float, hi: float) -> float:
    """Return x limited to [lo, hi]."""
    raise NotImplementedError


def lerp(a: float, b: float, t: float) -> float:
    raise NotImplementedError


def normalize(v: Vec2, fallback: Vec2 = (1.0, 0.0)) -> Vec2:
    """Unit vector; returns ``fallback`` when |v| is ~0."""
    raise NotImplementedError


def length(v: Vec2) -> float:
    raise NotImplementedError


def distance(a: Vec2, b: Vec2) -> float:
    raise NotImplementedError


def dot(a: Vec2, b: Vec2) -> float:
    raise NotImplementedError


def angle_between(a: Vec2, b: Vec2) -> float:
    """Smallest unsigned angle in radians, 0..pi."""
    raise NotImplementedError


def rotate(v: Vec2, radians: float) -> Vec2:
    raise NotImplementedError


def clamp_vec(v: Vec2, max_len: float) -> Vec2:
    """Clamp a vector's magnitude — used to normalise diagonal movement."""
    raise NotImplementedError


def move_toward(current: Vec2, target: Vec2, max_step: float) -> Vec2:
    """Step ``current`` toward ``target`` by at most ``max_step`` (no overshoot)."""
    raise NotImplementedError


def ease_out_quad(t: float) -> float:
    """Telegraph growth curve: fast start, snap at the end. t in 0..1."""
    raise NotImplementedError


def ease_in_out_cubic(t: float) -> float:
    raise NotImplementedError


def deg_to_rad(d: float) -> float:
    return d * math.pi / 180.0


def rad_to_deg(r: float) -> float:
    return r * 180.0 / math.pi
