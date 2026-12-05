"""Shared pytest fixtures: seeded RNG, a base config, and a headless arena.

WHY: every test must be deterministic. No test may use the global ``random`` module or
the wall clock. If a test needs randomness it takes the ``rng`` fixture.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from countershift.core.arena import Arena
from countershift.core.config import Config
from countershift.core.rng import Rng

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture()
def cfg() -> Config:
    """The real base config — tests should exercise the values the game uses."""
    return Config.load(REPO_ROOT / "configs" / "base.yaml")


@pytest.fixture()
def arena(cfg: Config) -> Arena:
    return Arena.from_config(cfg.section("arena"))


@pytest.fixture()
def rng() -> Rng:
    return Rng(seed=1234, stream="test")
