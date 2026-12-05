"""Metric definitions. Written down once so the report cannot drift from the code.

WHY THIS EXISTS
    "Win rate" sounds unambiguous until you must decide what a draw is, or whether a
    boss that dies at 89 s counts the same as one that lasts 5 s. Ambiguity here turns
    into a report that argues with its own graphs.

METRICS (v1, all defined on FightResult)
    boss_win_rate        fraction of fights ending BOSS_WIN. Primary outcome.
    player_win_rate      1 - boss_win_rate (draws counted separately, reported).
    timeout_rate         fraction hitting max_fight_seconds. A high timeout rate for a
                         "camping" bot is itself a finding: nobody can close.
    mean_duration        mean time to kill or be killed (timeouts excluded from the
                         *difficulty* metric, included in the *pacing* metric — report
                         both, label them clearly).
    boss_dpm / player_dpm    damage per minute, both directions.
    damage_ratio         boss dealt / player dealt. Cleaner than two DPM numbers for a
                         single "who is winning the exchange" number.
    adaptation_speed     (a) seconds of the fight during which the policy was still
                             exploring > 10% of the time;
                         (b) one-shot metric: decisions until the policy's argmax mode
                             per style stopped changing (convergence step).
                         Report BOTH — (a) is honest, (b) is intuitive.
    mode_entropy         Shannon entropy of time spent per mode over a fight. Low =
                         predictable/boring, high = random/illegible. The sweet spot is
                         the design target and belongs on a graph.
    counter_accuracy     for adaptive policies: of all decisions, how many chose the
                         rule table's recommended mode after learning converged. Tells
                         you whether learning *agrees* with the hand-designed counters
                         (it need not — a disagreement is an interesting result).
    style_detect_f1      (joins the classifier eval) how well the live classifier
                         tracked ground truth during the fight.

STATISTICAL HONESTY
    * Report mean + 95% CI (bootstrap over seeds) for win rate; a 20-seed run has a
      +-10% CI, which is not enough to claim a 5% improvement. State the CI.
    * Paired comparison (same seed, same bot, static vs adaptive) — pairing removes the
      spawn/bot variance and is the only way to see a small-but-real adaptation gain.
    * Never compare policies across different bot mixes.

STATUS: STUB — definitions agreed, bodies pending.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def boss_win_rate(df: pd.DataFrame) -> float:
    raise NotImplementedError


def mean_duration(df: pd.DataFrame, exclude_timeouts: bool = True) -> float:
    raise NotImplementedError


def damage_ratio(df: pd.DataFrame) -> float:
    raise NotImplementedError


def adaptation_speed(df: pd.DataFrame) -> dict[str, float]:
    """Both the honest (exploration fraction) and intuitive (convergence step) forms."""
    raise NotImplementedError


def mode_entropy(df: pd.DataFrame) -> float:
    """Shannon entropy of the mode-time distribution. Needs per-fight mode_counts."""
    raise NotImplementedError


def bootstrap_ci(values: np.ndarray, n: int = 2000, ci: float = 0.95) -> tuple[float, float]:
    raise NotImplementedError


def paired_delta(df: pd.DataFrame, static_policy: str, adaptive_policy: str,
                 metric: str = "boss_win_rate") -> dict[str, float]:
    """Same-seed paired difference + CI. The headline number of the project."""
    raise NotImplementedError


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """groupby(policy, bot) -> the table that goes in the report."""
    raise NotImplementedError
