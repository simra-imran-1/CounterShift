"""Training-set construction: synthetic player corpus with ground-truth style labels.

WHY THIS EXISTS
    A supervised classifier needs labels. We do not have human data (and cannot collect
    enough in a semester), so we generate it: scripted bots with *known* archetypes,
    replayed through the real simulation, sampled at the real window rate. That makes
    the corpus self-consistent with the live features — the classic mistake is
    training on offline-generated distributions that the game never actually produces.

DATASET DESIGN
    For each seeded fight we also randomise the *player* within an archetype:
      - archetype: berserker(AGG) / turtle(DEF) / opportunist(H&R) / balanced
      - mixing weight alpha: blend this archetype with a random other one (0..0.5)
        -> prevents crisp, unrealistic decision boundaries
      - reaction delay, aim noise, jitter strength, dodge discipline
      - boss policy is CYCLED (static + every mode + adaptive) so the classifier never
        learns "this is what an aggressive player looks like against CHASE" only.
        Debias step, critical, called out in the report.

    Then we label each window by the *archetype* (not by the boss's opinion).

SPLIT POLICY
    Split by FIGHT, not by window. Windows from the same fight are heavily correlated;
    splitting them leaks and produces a fake 99% accuracy.

STATUS: STUB — body pending (needs the simulation to exist).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class CorpusSpec:
    seed: int = 0
    n_fights: int = 400
    fight_seconds: float = 45.0
    archetypes: tuple[str, ...] = ("berserker", "turtle", "opportunist", "balanced")
    blend_max: float = 0.5
    boss_policies: tuple[str, ...] = ("static_chase", "static_ranged", "static_shield",
                                     "static_slam", "adaptive_rule", "adaptive_bandit")
    jitter: bool = True


class CorpusBuilder:
    """Generate labelled windows by running the simulation headlessly.

    TODO(build):
        * ``build(spec) -> pd.DataFrame`` one row per window with ground-truth columns:
            fight_id, seed, archetype, style_label, boss_policy, t_window,
            <FEATURE_NAMES...>, and *not* the outcome (no leakage).
        * ``write_parquet`` to ``assets/data/corpus_v<schema>.parquet``
        * ``split_by_fight(df, test_frac=0.25)`` -> (train, test) with NO fight overlap
    """

    def build(self, spec: CorpusSpec) -> pd.DataFrame:
        raise NotImplementedError("CorpusBuilder.build")

    @staticmethod
    def split_by_fight(df: pd.DataFrame, test_frac: float = 0.25,
                       seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
        raise NotImplementedError

    @staticmethod
    def load(path: Path) -> pd.DataFrame:
        raise NotImplementedError
