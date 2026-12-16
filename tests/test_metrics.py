"""Metric definitions are quoted in the report; they must match the code exactly."""

import numpy as np
import pandas as pd
from countershift.evaluation.metrics import (
    bootstrap_ci,
    boss_win_rate,
    mean_duration,
    paired_delta,
    timeout_rate,
)


def test_win_rate_on_a_hand_built_frame():
    frame = pd.DataFrame(
        {
            "policy": ["a"] * 6,
            "bot": ["r"] * 6,
            "seed": range(6),
            "outcome": ["boss_win"] * 4 + ["player_win", "draw"],
            "duration": [10, 11, 12, 13, 14, 90],
        }
    )
    assert boss_win_rate(frame) == 4 / 6
    assert timeout_rate(frame) == 1 / 6


def test_timeouts_are_excluded_from_difficulty_duration():
    frame = pd.DataFrame({"outcome": ["player_win", "draw"], "duration": [10.0, 90.0]})
    assert mean_duration(frame) == 10.0


def test_bootstrap_ci_contains_the_mean():
    values = np.arange(20, dtype=float)
    low, high = bootstrap_ci(values)
    assert low <= values.mean() <= high


def test_paired_delta_uses_matching_seeds():
    frame = pd.DataFrame(
        {
            "policy": ["static", "static", "adaptive", "adaptive"],
            "bot": ["r"] * 4,
            "seed": [1, 2, 1, 3],
            "outcome": ["boss_win", "player_win", "player_win", "boss_win"],
        }
    )
    result = paired_delta(frame, "static", "adaptive")
    assert result["pairs"] == 1
    assert result["mean_delta"] == -1.0
