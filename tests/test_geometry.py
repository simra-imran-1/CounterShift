"""Geometry is the foundation of every AI feature — test it first and hardest."""

from __future__ import annotations

import itertools
import math

import pytest
from countershift.utils.geometry import (
    angle_between,
    clamp,
    clamp_vec,
    deg_to_rad,
    distance,
    ease_out_quad,
    length,
    move_toward,
    normalize,
    perpendicular,
    rotate,
)


def test_normalize_zero_returns_fallback():
    """A zero vector must not produce NaN — it returns the documented fallback."""
    assert normalize((0.0, 0.0)) == (1.0, 0.0)
    assert normalize((0.0, 0.0), fallback=(0.0, -1.0)) == (0.0, -1.0)
    for component in normalize((0.0, 0.0)):
        assert not math.isnan(component)


def test_normalize_scales_to_unit_length():
    for v in [(3.0, 4.0), (-7.0, 2.0), (0.0, -9.0), (1e-12, 0.0)]:
        n = normalize(v)
        assert length(n) == pytest.approx(1.0, abs=1e-9) or v == (1e-12, 0.0)


def test_move_toward_never_overshoots():
    """Stepping 100 units toward a point 10 away lands exactly on the point."""
    assert move_toward((0.0, 0.0), (10.0, 0.0), 100.0) == (10.0, 0.0)
    assert move_toward((0.0, 0.0), (10.0, 0.0), 4.0) == pytest.approx((4.0, 0.0))


def test_move_toward_is_exact_on_target():
    assert move_toward((5.0, 5.0), (5.0, 5.0), 3.0) == (5.0, 5.0)


def test_angle_between_is_symmetric_and_bounded():
    """angle_between(a, b) == angle_between(b, a), always within [0, pi]."""
    pairs = [((1.0, 0.0), (0.0, 1.0)), ((1.0, 0.0), (-1.0, 0.0)), ((2.0, 3.0), (-4.0, 1.0))]
    for a, b in pairs:
        ab, ba = angle_between(a, b), angle_between(b, a)
        assert ab == pytest.approx(ba)
        assert 0.0 <= ab <= math.pi


def test_angle_between_known_values():
    assert angle_between((1.0, 0.0), (0.0, 1.0)) == pytest.approx(math.pi / 2)
    assert angle_between((1.0, 0.0), (-1.0, 0.0)) == pytest.approx(math.pi)
    assert angle_between((1.0, 0.0), (1.0, 0.0)) == pytest.approx(0.0)


def test_angle_between_degenerate_is_zero():
    assert angle_between((0.0, 0.0), (1.0, 1.0)) == 0.0


def test_distance_is_euclidean():
    assert distance((0.0, 0.0), (3.0, 4.0)) == pytest.approx(5.0)
    assert distance((1.0, 1.0), (1.0, 1.0)) == 0.0


def test_clamp_bounds():
    assert clamp(5, 0, 10) == 5
    assert clamp(-3, 0, 10) == 0
    assert clamp(99, 0, 10) == 10


def test_clamp_vec_limits_magnitude():
    v = clamp_vec((3.0, 4.0), 1.0)
    assert length(v) == pytest.approx(1.0)
    # already short enough: untouched
    assert clamp_vec((0.3, 0.4), 1.0) == (0.3, 0.4)


def test_rotate_quarter_turn():
    x, y = rotate((1.0, 0.0), math.pi / 2)
    assert (x, y) == pytest.approx((0.0, 1.0))


def test_perpendicular_is_orthogonal():
    a, b = (2.0, 5.0), perpendicular((2.0, 5.0))
    assert a[0] * b[0] + a[1] * b[1] == pytest.approx(0.0)


def test_ease_out_quad_endpoints():
    """ease_out_quad(0) == 0, ease_out_quad(1) == 1, monotonic in between."""
    assert ease_out_quad(0.0) == 0.0
    assert ease_out_quad(1.0) == 1.0
    samples = [ease_out_quad(i / 20) for i in range(21)]
    assert all(b >= a for a, b in itertools.pairwise(samples))
    # clamps outside 0..1
    assert ease_out_quad(-1.0) == 0.0
    assert ease_out_quad(2.0) == 1.0


def test_deg_to_rad():
    assert deg_to_rad(180.0) == pytest.approx(math.pi)
