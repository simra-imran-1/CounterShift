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

The metric functions below are deliberately small and dataframe-friendly so the same
definitions are used by the sweep runner, notebooks, and report scripts.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def boss_win_rate(df: pd.DataFrame) -> float:
    if len(df) == 0:
        return 0.0
    return float((df["outcome"].astype(str) == "boss_win").mean())


def player_win_rate(df: pd.DataFrame) -> float:
    if len(df) == 0:
        return 0.0
    return float((df["outcome"].astype(str) == "player_win").mean())


def timeout_rate(df: pd.DataFrame) -> float:
    if len(df) == 0:
        return 0.0
    return float((df["outcome"].astype(str) == "draw").mean())


def mean_duration(df: pd.DataFrame, exclude_timeouts: bool = True) -> float:
    if "duration" not in df.columns:
        return float("nan")
    values = df
    if exclude_timeouts and "outcome" in values:
        values = values[values["outcome"].astype(str) != "draw"]
    if len(values) == 0:
        return float("nan")
    return float(values["duration"].mean())


def damage_ratio(df: pd.DataFrame) -> float:
    boss = float(df.get("boss_dmg", df.get("damage_dealt", pd.Series(dtype=float))).sum())
    player = float(df.get("player_dmg", df.get("damage_taken", pd.Series(dtype=float))).sum())
    return boss / player if player else float("nan")


def advantage(df: pd.DataFrame) -> float:
    """Bounded progress metric; positive values favour the boss."""
    if len(df) == 0:
        return float("nan")
    player_hp = pd.to_numeric(df.get("player_max_hp", pd.Series([1.0] * len(df))), errors="coerce")
    boss_hp = pd.to_numeric(df.get("boss_max_hp", pd.Series([1.0] * len(df))), errors="coerce")
    boss_dmg = pd.to_numeric(df.get("dmg_by_boss", df.get("boss_dmg", 0.0)), errors="coerce")
    player_dmg = pd.to_numeric(df.get("dmg_by_player", df.get("player_dmg", 0.0)), errors="coerce")
    return float(np.clip((boss_dmg / player_hp - player_dmg / boss_hp).mean(), -1.0, 1.0))


def time_to_50pct_boss_progress(df: pd.DataFrame) -> float:
    """Return the first time at which a fight has dealt half boss HP, else NaN."""
    if "time_to_50pct_boss_progress" in df.columns:
        values = pd.to_numeric(df["time_to_50pct_boss_progress"], errors="coerce")
        return float(values.mean()) if values.notna().any() else float("nan")
    return float("nan")


def time_to_kill(df: pd.DataFrame) -> float:
    if "time_to_kill" in df.columns:
        values = pd.to_numeric(df["time_to_kill"], errors="coerce")
        return float(values.mean()) if values.notna().any() else float("nan")
    if "outcome" not in df.columns or "duration" not in df.columns:
        return float("nan")
    values = pd.to_numeric(
        df.loc[df["outcome"].astype(str) == "boss_win", "duration"], errors="coerce"
    )
    return float(values.mean()) if values.notna().any() else float("nan")


def adaptation_speed(df: pd.DataFrame) -> dict[str, float]:
    """Both the honest (exploration fraction) and intuitive (convergence step) forms."""
    exploration = float(df.get("explore_rate", pd.Series([0.0])).mean())
    convergence = float(df.get("converge_time", pd.Series([float("nan")])).dropna().mean())
    return {"exploration_fraction": exploration, "convergence_step": convergence}


def mode_entropy(df: pd.DataFrame) -> float:
    """Shannon entropy of the mode-time distribution. Needs per-fight mode_counts."""
    import math

    totals: dict[str, float] = {}
    for value in df.get("mode_counts", []):
        if isinstance(value, str):
            import json

            value = json.loads(value)
        if isinstance(value, dict):
            for mode, seconds in value.items():
                totals[mode] = totals.get(mode, 0.0) + float(seconds)
    total = sum(totals.values())
    if total <= 0:
        return 0.0
    return float(-sum((v / total) * math.log(v / total) for v in totals.values() if v > 0))


def bootstrap_ci(values: np.ndarray, n: int = 2000, ci: float = 0.95) -> tuple[float, float]:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(0)
    samples = rng.choice(values, size=(n, values.size), replace=True).mean(axis=1)
    alpha = (1.0 - ci) / 2.0
    return float(np.quantile(samples, alpha)), float(np.quantile(samples, 1.0 - alpha))


def metric_summary(values) -> dict[str, float]:
    """Deterministic mean/std/bootstrap interval for a row-level metric."""
    array = np.asarray(values, dtype=float)
    array = array[np.isfinite(array)]
    if array.size == 0:
        return {
            "mean": float("nan"),
            "std": float("nan"),
            "ci_low": float("nan"),
            "ci_high": float("nan"),
        }
    low, high = bootstrap_ci(array)
    return {
        "mean": float(array.mean()),
        "std": float(array.std(ddof=1)) if array.size > 1 else 0.0,
        "ci_low": low,
        "ci_high": high,
    }


def paired_delta(
    df: pd.DataFrame, static_policy: str, adaptive_policy: str, metric: str = "boss_win_rate"
) -> dict[str, float]:
    """Same-seed paired difference + CI. The headline number of the project."""
    keys = [key for key in ("bot", "seed") if key in df.columns]
    if not keys:
        raise ValueError("paired_delta requires bot and seed columns")

    def values(frame: pd.DataFrame) -> pd.Series:
        if metric in frame.columns:
            return pd.to_numeric(frame[metric], errors="coerce")
        outcomes = frame["outcome"].astype(str)
        if metric == "boss_win_rate":
            return (outcomes == "boss_win").astype(float)
        if metric == "player_win_rate":
            return (outcomes == "player_win").astype(float)
        if metric == "timeout_rate":
            return (outcomes == "draw").astype(float)
        raise ValueError(f"metric {metric!r} is not present and has no row-level definition")

    left = df[df["policy"] == static_policy].copy().set_index(keys)
    right = df[df["policy"] == adaptive_policy].copy().set_index(keys)
    left["_metric"] = values(left.reset_index()).to_numpy()
    right["_metric"] = values(right.reset_index()).to_numpy()
    joined = left[["_metric"]].merge(
        right[["_metric"]],
        left_index=True,
        right_index=True,
        suffixes=("_static", "_adaptive"),
        how="inner",
    )
    deltas = joined["_metric_adaptive"] - joined["_metric_static"]
    lo, hi = bootstrap_ci(deltas.to_numpy())
    return {
        "mean_delta": float(deltas.mean()) if len(deltas) else 0.0,
        "ci_low": lo,
        "ci_high": hi,
        "pairs": float(len(deltas)),
    }


def paired_diff(
    df: pd.DataFrame, policy_a: str, policy_b: str, metric: str = "advantage"
) -> dict[str, float]:
    """Return the deterministic bootstrap difference for matched fights (B - A)."""
    work = df.copy()
    if metric == "advantage" and metric not in work.columns:
        player_hp = pd.Series(work.get("player_max_hp", 1), index=work.index, dtype=float)
        boss_hp = pd.Series(work.get("boss_max_hp", 1), index=work.index, dtype=float)
        work[metric] = pd.to_numeric(
            work.get("dmg_by_boss", work.get("boss_dmg", 0)), errors="coerce"
        ) / pd.to_numeric(player_hp, errors="coerce").clip(lower=1e-9) - pd.to_numeric(
            work.get("dmg_by_player", work.get("player_dmg", 0)), errors="coerce"
        ) / pd.to_numeric(boss_hp, errors="coerce").clip(lower=1e-9)
    return paired_delta(work, policy_a, policy_b, metric)


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """groupby(policy, bot) -> the table that goes in the report."""
    columns = [
        "policy",
        "bot",
        "boss_win_rate",
        "player_win_rate",
        "timeout_rate",
        "mean_duration",
        "damage_ratio",
        "mode_entropy",
        "guard_blocks",
        "converge_time",
        "style_acc",
        "style_unknown_frac",
        "classifier",
        "converged_rate",
        "counter_accuracy",
        "advantage",
        "advantage_std",
        "advantage_ci_low",
        "advantage_ci_high",
        "duration_std",
        "duration_ci_low",
        "duration_ci_high",
        "n",
        "switches_ai",
        "ai_switches_per_sec",
        "time_to_50pct_boss_progress",
        "time_to_kill",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)
    # Aborted cells are retained in index.csv as evidence, but they are not
    # valid observations for outcome, duration, or damage metrics.
    if "outcome" in df.columns:
        df = df[df["outcome"].astype(str) != "aborted"]
    if df.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    for (policy, bot), group in df.groupby(["policy", "bot"], dropna=False):
        adv_stats = metric_summary(
            group.get("advantage", pd.Series([advantage(group)] * len(group)))
        )
        duration_stats = metric_summary(group.get("duration", pd.Series(dtype=float)))
        rows.append(
            {
                "policy": policy,
                "bot": bot,
                "boss_win_rate": boss_win_rate(group),
                "player_win_rate": player_win_rate(group),
                "timeout_rate": timeout_rate(group),
                "mean_duration": mean_duration(group),
                "damage_ratio": damage_ratio(group),
                "mode_entropy": float(group["mode_entropy"].mean())
                if "mode_entropy" in group
                else 0.0,
                "guard_blocks": float(group["guard_blocks"].mean())
                if "guard_blocks" in group
                else 0.0,
                "converge_time": float(group["converge_time"].dropna().mean())
                if "converge_time" in group and group["converge_time"].notna().any()
                else float("nan"),
                "style_acc": float(group["style_acc"].mean(skipna=True))
                if "style_acc" in group
                else float("nan"),
                "style_unknown_frac": float(group["style_unknown_frac"].mean(skipna=True))
                if "style_unknown_frac" in group
                else float("nan"),
                "converged_rate": float(group["converged"].mean())
                if "converged" in group
                else float("nan"),
                "counter_accuracy": float(group["counter_accuracy"].mean())
                if "counter_accuracy" in group and group["counter_accuracy"].notna().any()
                else float("nan"),
                "classifier": (
                    ",".join(sorted(group["classifier"].dropna().astype(str).unique()))
                    if "classifier" in group and group["classifier"].notna().any()
                    else "unknown"
                ),
                "advantage": advantage(group),
                "advantage_std": adv_stats["std"],
                "advantage_ci_low": adv_stats["ci_low"],
                "advantage_ci_high": adv_stats["ci_high"],
                "duration_std": duration_stats["std"],
                "duration_ci_low": duration_stats["ci_low"],
                "duration_ci_high": duration_stats["ci_high"],
                "n": len(group),
                "switches_ai": float(group["switches_ai"].mean())
                if "switches_ai" in group
                else float("nan"),
                "ai_switches_per_sec": float(group["ai_switches_per_sec"].mean())
                if "ai_switches_per_sec" in group
                else float("nan"),
                "time_to_50pct_boss_progress": time_to_50pct_boss_progress(group),
                "time_to_kill": time_to_kill(group),
            }
        )
    return pd.DataFrame(rows)
