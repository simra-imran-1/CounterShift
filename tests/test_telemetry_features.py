"""Feature definitions are the classifier's contract — verify against synthetic traces
where the correct answer is obvious by construction."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.skip(reason="skeleton: implement with telemetry/ (M3)")


def test_perfect_rusher_features():
    """A synthetic trace that closes distance at max speed and attacks on cooldown must
    produce low avg_distance, high attack_rate, low idle_ratio, negative closing_speed."""


def test_camper_features():
    """A stationary far-away trace -> high avg_distance, high idle_ratio, low attack_rate."""


def test_hit_and_run_index_separates_patterns():
    """Burst-then-retreat attacks score high; stand-and-trade attacks score low, even
    when attack_rate and avg_distance are identical. This is the feature that makes
    AGGRESSIVE and HIT_AND_RUN separable — if it fails, the classifier cannot work."""


def test_warmup_returns_none():
    """features() must return None before min_samples_ready samples exist."""


def test_no_nan_in_feature_vector():
    """sklearn rejects NaN. Every feature must be finite for every window shape,
    including a 1-sample window and a perfectly-still window."""
