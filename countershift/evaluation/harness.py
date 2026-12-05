"""Headless sweep runner: the experiment engine behind every claim in the report.

WHY THIS EXISTS
    The proposal's evaluation clause: compare static vs adaptive over hundreds of
    fights. That requires a runner that can execute (policies x bots x seeds) quickly,
    deterministically, and dump rows a notebook can plot. This is it.

THE EXPERIMENT MATRIX
    policies : static_chase, static_ranged, static_shield, static_slam,
               rule_based, bandit_ucb, q_learning            (7)
    bots     : rusher, kiter, camper, random, blended, noisy_human   (6)
    seeds    : 0..N-1 (N>=20 for stats, 5 for smoke)               (20)
    => 840 fights for a full sweep. At ~3-8 ms/fight headless that is seconds.

    Plus a LEARNING CURVE run: same bot, q_learning, 30 sequential fights, one seed
    stream -> the "it improves" plot. Separate entry point because fights are no longer
    independent (that is the whole point).

DESIGN DECISIONS THAT MATTER
    * Fights are independent and parallelisable (multiprocessing.Pool). Learning curves
      are sequential by nature — keep them in their own runner.
    * Each fight gets its own logger directory; the sweep writes one index.csv.
    * Failures are recorded as rows with outcome=aborted, never swallowed: a silent
      exception in one cell of the matrix is the classic way to get a fake result.

STATUS: STUB — matrix agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


@dataclass
class SweepSpec:
    policies: list[str] = field(default_factory=lambda: [
        "static_chase", "static_ranged", "static_shield", "static_slam",
        "rule_based", "bandit_ucb", "q_learning",
    ])
    bots: list[str] = field(default_factory=lambda: [
        "rusher", "kiter", "camper", "random", "blended", "noisy_human",
    ])
    seeds: list[int] = field(default_factory=lambda: list(range(20)))
    max_fight_seconds: float = 90.0
    out_dir: str = "data/sweeps"
    workers: int = 1                 # >1 -> multiprocessing
    save_logs: bool = True           # False for pure number-crunching speed

    def cells(self) -> int:
        return len(self.policies) * len(self.bots) * len(self.seeds)


class SweepRunner:
    """Runs the matrix and writes ``index.csv`` + a summary table.

    TODO(build):
        * ``run(spec) -> pd.DataFrame`` (the index)
        * ``_run_cell(policy, bot, seed) -> dict`` in a worker (pickle-safe args)
        * progress via tqdm on stderr only (stdout stays clean for piping)
        * ``summary(df) -> pd.DataFrame`` -> groupby(policy, bot) -> metrics.py
    """

    def __init__(self, spec: SweepSpec) -> None:
        self.spec = spec

    def run(self) -> pd.DataFrame:
        raise NotImplementedError("SweepRunner.run")


class LearningCurveRunner:
    """Sequential fights with a persistent learner -> per-fight performance over time.

    TODO(build):
        * ``run(policy_kind, bot, fights=30, seed=0) -> pd.DataFrame``
        * one row per fight: fight_idx, outcome, duration, boss_dmg, player_dmg,
          explore_rate, mode_entropy, and (for bandit/q) the argmax mode per style
        * supports checkpointing the learned state every K fights (so a crash does not
          cost a 30-fight run) — and those checkpoints become the report figures
    """

    def run(self, policy_kind: str, bot: str, fights: int = 30, seed: int = 0) -> pd.DataFrame:
        raise NotImplementedError("LearningCurveRunner.run")
