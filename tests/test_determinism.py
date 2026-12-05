"""A fight must be a pure function of (config, seed, controller, policy).

Without this, "the boss sometimes does something weird" is unfalsifiable.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.skip(reason="skeleton: implement with play/fight.py (M2)")


def test_same_seed_same_outcome():
    """Two headless fights with identical inputs produce identical FightResults."""


def test_different_seed_differs():
    """A different seed must produce a different fight — otherwise the seed is unused."""


def test_replay_divergence_is_zero_frames():
    """Recorded intents replayed through the sim reproduce the same snapshot sequence."""


def test_rng_fork_is_stable():
    """Adding a new RNG stream must not change the values of existing streams."""
