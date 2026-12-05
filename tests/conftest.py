"""Shared pytest fixtures: seeded RNG, a base config, and a headless fight.

WHY: every test must be deterministic. No test may use the global ``random`` module or
the wall clock. If a test needs randomness it takes the ``rng`` fixture.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture()
def cfg():
    """Base config. TODO(build): return ``Config.load(REPO_ROOT / 'configs/base.yaml')``."""
    raise NotImplementedError("return Config.load(REPO_ROOT / 'configs/base.yaml')")


@pytest.fixture()
def rng():
    """Seeded RNG. TODO(build): return ``Rng(seed=1234, stream='test')``."""
    raise NotImplementedError("return Rng(seed=1234, stream='test')")


@pytest.fixture()
def arena():
    """A 912x552 arena with no obstacles. TODO(build): return ``Arena(912, 552)``."""
    raise NotImplementedError("return Arena(912, 552)")
