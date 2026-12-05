"""The mechanics promises from the design docs. Each of these is a "never" in prose."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.skip(reason="skeleton: implement with combat/ (M2)")


def test_slam_never_damages_before_telegraph_completes():
    """The telegraph contract: damage can only land after >= telegraph_min_duration."""


def test_telegraph_geometry_matches_hit_geometry():
    """The drawn radius and the damaging radius come from the same value."""


def test_dodge_iframes_prevent_damage():
    """Damage during dodge i-frames is fully ignored and does not shorten the cooldown."""


def test_attack_cooldown_is_enforced():
    """Spamming attack cannot exceed 1/attack_cooldown attacks per second."""


def test_shield_reduces_damage_by_the_configured_multiplier():
    pass


def test_vulnerable_window_doubles_damage():
    """The post-shield drop window must be a real, exploitable reward."""


def test_no_module_writes_hp_outside_resolution():
    """Grep-level guarantee that hp is only mutated in combat/resolution.py."""
