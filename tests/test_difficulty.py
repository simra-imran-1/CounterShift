from __future__ import annotations

import pytest
from countershift.core.config import load_config
from countershift.evaluation.harness import SweepSpec


def test_difficulty_presets_resolve_live_hp() -> None:
    cfg = load_config("base")
    medium = cfg.with_difficulty("medium")
    assert medium.get("boss.max_hp") == 2450
    assert medium.get("player.max_hp") == 780
    assert cfg.with_difficulty("easy").get("player.max_hp") < medium.get("player.max_hp")
    assert cfg.with_difficulty("hard").get("player.max_hp") > medium.get("player.max_hp")


def test_unknown_difficulty_lists_valid_names() -> None:
    with pytest.raises(ValueError, match=r"easy.*hard.*medium"):
        load_config("base").with_difficulty("impossible")


def test_sweep_spec_carries_difficulty() -> None:
    assert (
        SweepSpec(policies=["static_chase"], bots=["rusher"], difficulty="hard").difficulty
        == "hard"
    )
