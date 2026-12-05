"""scikit-learn style API for the simulation — for experiments and notebooks.

WHY THIS EXISTS
    The team will spend a lot of time in notebooks ("does this feature separate styles?",
    "what if slam_windup is 0.7?"). Making the sim look like an sklearn estimator means
    a notebook never needs to know about clocks, windows, or event buses:

        from countershift.api import Sim
        sim = Sim.from_config("configs/base.yaml")
        df = sim.run(policy="q_learning", player="rusher", seconds=60, seed=3)

DESIGN
    * ``Sim`` is a thin facade over Session/Fight — no new logic, no state of its own.
    * Every method is deterministic given ``seed``.
    * Returns tidy DataFrames, never nested dicts, because that is what pandas and the
      plotting code already expect.

STATUS: STUB — facade agreed, bodies pending.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


class Sim:
    """Facade: run fights and get DataFrames back."""

    def __init__(self, config: str | Path = "configs/base.yaml", seed: int = 0) -> None:
        self.config = config
        self.seed = seed

    @classmethod
    def from_config(cls, path: str | Path, seed: int = 0) -> "Sim":
        raise NotImplementedError

    def run(self, policy: str = "rule_based", player: str = "rusher",
            seconds: float = 60.0, seed: int | None = None) -> pd.DataFrame:
        """Run one fight headless; return the per-window sample DataFrame."""
        raise NotImplementedError

    def sweep(self, policies: list[str] | None = None, players: list[str] | None = None,
              seeds: int = 10) -> pd.DataFrame:
        """Run a small matrix; return the per-fight index DataFrame."""
        raise NotImplementedError

    def features(self, policy: str = "rule_based", player: str = "rusher",
                 seconds: float = 60.0) -> pd.DataFrame:
        """Just the feature stream — handy for notebook exploration."""
        raise NotImplementedError
