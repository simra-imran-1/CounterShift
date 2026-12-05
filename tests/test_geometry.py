"""Geometry is the foundation of every AI feature — test it first and hardest."""

from __future__ import annotations

import math

import pytest

pytestmark = pytest.mark.skip(reason="skeleton: implement with utils/geometry.py (M1)")


def test_normalize_zero_returns_fallback():
    """A zero vector must not produce NaN — it returns the documented fallback."""


def test_move_toward_never_overshoots():
    """Stepping 100 units toward a point 10 away lands exactly on the point."""


def test_angle_between_is_symmetric_and_bounded():
    """angle_between(a, b) == angle_between(b, a), always within [0, pi]."""


def test_distance_is_euclidean():
    pass


def test_ease_out_quad_endpoints():
    """ease_out_quad(0) == 0, ease_out_quad(1) == 1, monotonic in between."""
