"""Every report figure, generated from the sweep index. One function per figure.

WHY THIS EXISTS
    The figures ARE the argument. Naming them here (and giving each an expected shape)
    means we can tell during the build whether the project is actually working — if
    "fig_learn_curve" goes flat, the learning is broken, and we know before the report.

THE FIGURE SET (target: 8 figures + 1 table)
    fig_01_heatmap_winrate.png     policy x bot win-rate heatmap. Expect: each static
                                   policy strong vs. one bot and weak vs. others; the
                                   adaptive policies should be strong(er) across the row.
    fig_02_learn_curve.png         boss win rate vs. fight index (q_learning, bandit,
                                   rule) against 2-3 bots, with CIs. Expect: rising
                                   curves for learners, flat for rule.
    fig_03_adapt_speed.png         decisions-to-converge, box/violin per policy.
    fig_04_mode_usage.png          stacked mode-time per (policy, bot). Shows *what*
                                   was learned, not just that something was.
    fig_05_qtable_heatmap.png      learned Q values per (style, bracket) x mode.
                                   The single best "look at its brain" image.
    fig_06_bandit_bars.png         mean reward per mode per style with confidence
                                   intervals and visit counts.
    fig_07_duration_pacing.png     fight duration distributions static vs adaptive.
                                   Guards against "it wins by stalling".
    fig_08_classifier.png          confusion matrix + per-class recall + calibration.
    fig_09_robustness.png          classifier accuracy vs. injected noise.
    table_01_summary.csv           the numbers table.

STYLE RULES (so the figures look like one document)
    * Same palette as the game (theme.py) — the report and the game feel like one thing.
    * No 3D, no gradients, no default matplotlib rainbow. Grid at 15% alpha.
    * Every axis labelled with units; every figure self-contained (title + legend).
    * Save at 200 dpi, tight bbox, consistent size 8x5 in.

STATUS: STUB — figure list agreed, bodies pending.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def fig_heatmap_winrate(df: pd.DataFrame, out: Path) -> Path:
    raise NotImplementedError


def fig_learn_curve(df: pd.DataFrame, out: Path) -> Path:
    raise NotImplementedError


def fig_adapt_speed(df: pd.DataFrame, out: Path) -> Path:
    raise NotImplementedError


def fig_mode_usage(df: pd.DataFrame, out: Path) -> Path:
    raise NotImplementedError


def fig_qtable_heatmap(state: dict, out: Path) -> Path:
    raise NotImplementedError


def fig_bandit_bars(state: dict, out: Path) -> Path:
    raise NotImplementedError


def fig_duration_pacing(df: pd.DataFrame, out: Path) -> Path:
    raise NotImplementedError


def fig_classifier(eval_report: dict, out: Path) -> Path:
    raise NotImplementedError


def fig_robustness(curve: pd.DataFrame, out: Path) -> Path:
    raise NotImplementedError


def build_all(index_df: pd.DataFrame, out_dir: Path) -> list[Path]:
    """Generate the full figure set. Used by ``scripts/run_eval.py``."""
    raise NotImplementedError
