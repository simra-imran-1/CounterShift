"""Metric definitions are quoted in the report; they must match the code exactly."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.skip(reason="skeleton: implement with evaluation/metrics.py (M10)")


def test_win_rate_on_a_hand_built_frame():
    """4 boss wins + 1 player win + 1 draw -> boss_win_rate == 4/6, timeout counted apart."""


def test_timeouts_are_excluded_from_difficulty_duration():
    """A 90 s timeout must not inflate mean kill time."""


def test_bootstrap_ci_contains_the_mean():
    pass


def test_paired_delta_uses_matching_seeds():
    """Paired comparison must join on (policy, bot, seed) and drop non-matching cells."""
