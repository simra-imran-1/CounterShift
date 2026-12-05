"""Learning-update correctness. If the TD update is wrong, every learned number in the
report is wrong, and it will not be obvious from a graph."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.skip(reason="skeleton: implement with policy/ (M8-M9)")


def test_q_update_matches_hand_computed_td():
    """One update with a known reward must move Q by exactly alpha*(r + gamma*max - Q)."""


def test_q_values_are_clipped():
    """A single freak interval cannot push a cell outside the configured clip range."""


def test_epsilon_decays_and_floors():
    """epsilon follows eps0 * decay^fight and never falls below eps_min."""


def test_bandit_incremental_mean():
    """The running mean matches the arithmetic mean of the observed rewards."""


def test_ucb_prefers_unvisited_arms():
    """With each arm pulled once, UCB must explore all arms before committing."""


def test_rule_table_has_an_entry_for_every_style():
    """No style may fall through to no decision — UNKNOWN included."""


def test_guard_blocks_switch_during_telegraph():
    """A decision arriving mid-telegraph is rejected, and counted."""


def test_exploration_cap_is_respected():
    """An adversarial policy demanding exploration every tick is capped per fight."""
