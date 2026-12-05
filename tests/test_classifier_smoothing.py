"""Temporal smoothing is what stops the boss from looking glitchy. It is 30 lines and
it is load-bearing — test it explicitly."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.skip(reason="skeleton: implement with modeling/ (M5)")


def test_single_outlier_does_not_switch_style():
    """agg, agg, DEF, agg, agg must still report AGGRESSIVE (k-of-n voting)."""


def test_sustained_change_switches_within_n_windows():
    """Five consecutive DEFENSIVE windows must switch the reported style."""


def test_low_confidence_is_rejected():
    """Predictions below the confidence floor never change the reported style."""


def test_hold_time_is_tracked():
    """hold_time resets on a switch and grows while the style is stable."""


def test_unknown_is_permitted_during_warmup():
    """With fewer than min_samples, the estimator reports UNKNOWN rather than guessing."""
