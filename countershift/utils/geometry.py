"""Vector helpers. Pure, tiny, unit-tested — used by sim, AI, and render alike.

CONVENTIONS
    * All angles in RADIANS internally; degrees only at the config/HUD boundary.
    * No numpy here: these are called a few thousand times per fight and numpy's
      per-call overhead dominates at these sizes. Use math.
    * Degenerate inputs never raise and never return NaN: zero-length vectors return
      the documented fallback.
"""

from __future__ import annotations

import math

from countershift.core.types import Vec2


def clamp(x: float, lo: float, hi: float) -> float:
    """Return x limited to [lo, hi]."""
    return lo if x < lo else hi if x > hi else x


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def length(v: Vec2) -> float:
    return math.hypot(v[0], v[1])


def distance(a: Vec2, b: Vec2) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def dot(a: Vec2, b: Vec2) -> float:
    return a[0] * b[0] + a[1] * b[1]


def normalize(v: Vec2, fallback: Vec2 = (1.0, 0.0)) -> Vec2:
    """Unit vector; returns ``fallback`` when |v| is ~0 (never NaN)."""
    mag = math.hypot(v[0], v[1])
    if mag <= 1e-9:
        return fallback
    return (v[0] / mag, v[1] / mag)


def angle_between(a: Vec2, b: Vec2) -> float:
    """Smallest unsigned angle in radians, 0..pi. Degenerate input -> 0."""
    la, lb = math.hypot(*a), math.hypot(*b)
    if la <= 1e-9 or lb <= 1e-9:
        return 0.0
    cos = dot(a, b) / (la * lb)
    return math.acos(clamp(cos, -1.0, 1.0))


def rotate(v: Vec2, radians: float) -> Vec2:
    c, s = math.cos(radians), math.sin(radians)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def clamp_vec(v: Vec2, max_len: float) -> Vec2:
    """Clamp a vector's magnitude — used to normalise diagonal movement."""
    mag = math.hypot(v[0], v[1])
    if mag <= max_len or mag <= 1e-9:
        return v
    scale = max_len / mag
    return (v[0] * scale, v[1] * scale)


def move_toward(current: Vec2, target: Vec2, max_step: float) -> Vec2:
    """Step ``current`` toward ``target`` by at most ``max_step`` (never overshoots)."""
    delta = (target[0] - current[0], target[1] - current[1])
    dist = math.hypot(*delta)
    if dist <= max_step or dist <= 1e-9:
        return target
    scale = max_step / dist
    return (current[0] + delta[0] * scale, current[1] + delta[1] * scale)


def direction_to(a: Vec2, b: Vec2, fallback: Vec2 = (1.0, 0.0)) -> Vec2:
    """Unit vector from a toward b."""
    return normalize((b[0] - a[0], b[1] - a[1]), fallback)


def perpendicular(v: Vec2) -> Vec2:
    """Rotate 90 degrees counter-clockwise — used for strafing."""
    return (-v[1], v[0])


def ease_out_quad(t: float) -> float:
    """Telegraph growth curve: fast start, snap at the end. t in 0..1."""
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) * (1.0 - t)


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def ease_out_back(t: float, overshoot: float = 1.70158) -> float:
    """Slight overshoot — good for HUD chips popping in."""
    t = clamp(t, 0.0, 1.0)
    c3 = overshoot + 1
    return 1 + c3 * (t - 1) ** 3 + overshoot * (t - 1) ** 2


def deg_to_rad(d: float) -> float:
    return d * math.pi / 180.0


def rad_to_deg(r: float) -> float:
    return r * 180.0 / math.pi
