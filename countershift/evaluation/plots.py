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

import warnings
from pathlib import Path

import pandas as pd


def _save(fig, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200, bbox_inches="tight")
    import matplotlib.pyplot as plt

    plt.close(fig)
    return out


def _plt():
    import matplotlib.pyplot as plt

    return plt


def fig_heatmap_winrate(df: pd.DataFrame, out: Path) -> Path:
    """Policy-by-bot win-rate heatmap."""
    if "boss_win_rate" not in df.columns:
        from countershift.evaluation.metrics import summarize

        df = summarize(df)
    return _fig_heatmap_winrate(df, out)


def _fig_heatmap_winrate(df: pd.DataFrame, out: Path) -> Path:
    plt = _plt()
    table = df.pivot_table(index="policy", columns="bot", values="boss_win_rate", aggfunc="mean")
    fig, ax = plt.subplots(figsize=(8, 5))
    if table.empty:
        ax.text(0.5, 0.5, "No valid fight rows", ha="center", va="center")
        ax.set_axis_off()
        return _save(fig, out)
    image = ax.imshow(table.fillna(0).to_numpy(), vmin=0, vmax=1, aspect="auto", cmap="viridis")
    ax.set(
        xticks=range(len(table.columns)),
        xticklabels=table.columns,
        yticks=range(len(table.index)),
        yticklabels=table.index,
        title="Boss win rate",
        xlabel="Bot",
        ylabel="Policy",
    )
    ax.grid(False)
    fig.colorbar(image, ax=ax, label="win rate")
    return _save(fig, out)


def fig_learn_curve(df: pd.DataFrame, out: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 5))
    for policy, group in df.groupby("policy"):
        x = group.get("fight_idx", group.index)
        ax.plot(x, group["boss_win_rate"].rolling(5, min_periods=1).mean(), label=policy)
    ax.set(title="Learning curve", xlabel="Fight", ylabel="Boss win rate")
    ax.grid(alpha=0.15)
    ax.legend()
    return _save(fig, out)


def fig_adapt_speed(df: pd.DataFrame, out: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 5))
    column = "converge_time" if "converge_time" in df else "duration"
    if df.empty or column not in df:
        ax.text(0.5, 0.5, "No adaptation measurements", ha="center", va="center")
    else:
        df.boxplot(column=column, by="policy", ax=ax, rot=30)
    ax.set_title("Adaptation speed")
    fig.suptitle("")
    ax.set_ylabel("seconds")
    return _save(fig, out)


def fig_mode_usage(df: pd.DataFrame, out: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 5))
    if "mode_counts" in df:
        rows = []
        import json

        for _, row in df.iterrows():
            value = row["mode_counts"]
            value = json.loads(value) if isinstance(value, str) else value
            for mode, seconds in (value or {}).items():
                rows.append({"policy": row["policy"], "mode": mode, "seconds": seconds})
        if rows:
            pd.DataFrame(rows).groupby(["policy", "mode"])["seconds"].mean().unstack(
                fill_value=0
            ).plot.bar(stacked=True, ax=ax)
    ax.set(title="Mode usage", ylabel="seconds")
    ax.legend(title="mode")
    return _save(fig, out)


def fig_qtable_heatmap(state: dict, out: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 5))
    frame = state if isinstance(state, pd.DataFrame) else pd.DataFrame(state)
    if {"style", "phase", "mode", "q"} <= set(frame.columns) and not frame.empty:
        pivot = frame.assign(
            state=frame["style"].astype(str) + ":" + frame["phase"].astype(str)
        ).pivot(index="state", columns="mode", values="q")
        image = ax.imshow(pivot.fillna(0), aspect="auto", cmap="coolwarm")
        ax.set(
            xticks=range(len(pivot.columns)),
            xticklabels=pivot.columns,
            yticks=range(len(pivot.index)),
            yticklabels=pivot.index,
            title="Q-table",
        )
        fig.colorbar(image, ax=ax, label="Q value")
    else:
        ax.text(0.5, 0.5, "Q-table artifact unavailable", ha="center", va="center")
    return _save(fig, out)


def fig_bandit_bars(state: dict, out: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 5))
    frame = state if isinstance(state, pd.DataFrame) else pd.DataFrame(state)
    if {"style", "mode", "mean"} <= set(frame.columns) and not frame.empty:
        frame.pivot(index="style", columns="mode", values="mean").plot.bar(ax=ax)
    else:
        ax.text(0.5, 0.5, "Bandit artifact unavailable", ha="center", va="center")
    ax.set(title="Bandit mean reward", ylabel="reward")
    ax.grid(axis="y", alpha=0.15)
    return _save(fig, out)


def fig_duration_pacing(df: pd.DataFrame, out: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 5))
    if df.empty:
        ax.text(0.5, 0.5, "No duration measurements", ha="center", va="center")
    else:
        df.boxplot(column="duration", by="policy", ax=ax, rot=30)
    ax.set_title("Fight duration")
    fig.suptitle("")
    ax.set_ylabel("seconds")
    return _save(fig, out)


def fig_classifier(eval_report: dict, out: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 5))
    values = eval_report.get("f1", eval_report.get("macro_f1", 0.0))
    ax.bar(["macro F1"], [values])
    ax.set_ylim(0, 1)
    ax.set_title("Classifier evaluation")
    return _save(fig, out)


def fig_robustness(curve: pd.DataFrame, out: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 5))
    x = curve.get("noise", curve.index)
    y = curve.get("accuracy", curve.iloc[:, -1])
    ax.plot(x, y, marker="o")
    ax.set(title="Classifier robustness", xlabel="noise", ylabel="accuracy")
    ax.grid(alpha=0.15)
    return _save(fig, out)


def build_all(index_df: pd.DataFrame, out_dir: Path) -> list[Path]:
    """Generate the full figure set. Used by ``scripts/run_eval.py``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = []
    if index_df.empty:
        index_df = pd.DataFrame(
            {
                "policy": ["none"],
                "bot": ["none"],
                "outcome": ["aborted"],
                "duration": [0.0],
                "mode_counts": [{}],
                "explore_rate": [0.0],
            }
        )
    if {"policy", "bot", "outcome"} <= set(index_df.columns):
        outputs.append(fig_heatmap_winrate(index_df, out_dir / "fig_01_heatmap_winrate.png"))
    else:
        warnings.warn(
            "skipping win-rate heatmap: policy/bot/outcome columns are missing", stacklevel=2
        )
    if "outcome" in index_df.columns:
        curve = index_df.copy()
        if "fight_idx" not in curve.columns:
            curve["fight_idx"] = curve.groupby("policy").cumcount()
        curve["boss_win_rate"] = (curve["outcome"].astype(str) == "boss_win").astype(float)
        outputs.append(fig_learn_curve(curve, out_dir / "fig_02_learn_curve.png"))
    if "duration" in index_df.columns and "policy" in index_df.columns:
        outputs.append(fig_duration_pacing(index_df, out_dir / "fig_07_duration_pacing.png"))
    else:
        warnings.warn("skipping duration figure: duration/policy columns are missing", stacklevel=2)
    if "mode_counts" in index_df.columns and "policy" in index_df.columns:
        outputs.append(fig_mode_usage(index_df, out_dir / "fig_04_mode_usage.png"))
    else:
        warnings.warn(
            "skipping mode-usage figure: mode_counts/policy columns are missing", stacklevel=2
        )
    if "converge_time" in index_df.columns or "explore_rate" in index_df.columns:
        outputs.append(fig_adapt_speed(index_df, out_dir / "fig_03_adapt_speed.png"))
    else:
        warnings.warn("skipping adaptation-speed figure: convergence data is missing", stacklevel=2)
    # The remaining figures are intentionally generated even when a sweep has no
    # learner artifacts yet; a report build should be complete and visibly show
    # missing inputs rather than silently omitting promised deliverables.
    q_state = pd.DataFrame(columns=["style", "phase", "mode", "q"])
    q_path = Path("models/q_table.json")
    if q_path.exists():
        import json

        from countershift.policy.qlearning import QTable

        q_state = QTable.from_json(
            json.loads(q_path.read_text(encoding="utf-8")).get("table", {})
        ).as_frame()
    outputs.append(fig_qtable_heatmap(q_state, out_dir / "fig_05_qtable_heatmap.png"))
    bandit_state = pd.DataFrame(columns=["style", "mode", "mean"])
    bandit_path = Path("models/bandit.json")
    if bandit_path.exists():
        import json

        from countershift.policy.bandit_policy import BanditTable

        bandit_state = BanditTable.from_json(
            json.loads(bandit_path.read_text(encoding="utf-8")).get("table", {})
        ).as_frame()
    outputs.append(fig_bandit_bars(bandit_state, out_dir / "fig_06_bandit_bars.png"))
    report = {}
    report_path = Path("reports/classifier_eval.json")
    if report_path.exists():
        import json

        report = json.loads(report_path.read_text(encoding="utf-8"))
    outputs.append(fig_classifier(report, out_dir / "fig_08_classifier.png"))
    robustness_path = Path("reports/classifier_robustness.csv")
    if robustness_path.exists():
        curve = pd.read_csv(robustness_path)
    elif report.get("robustness"):
        curve = pd.DataFrame(report["robustness"])
    else:
        curve = pd.DataFrame({"noise": [0.0], "accuracy": [report.get("accuracy", 0.0)]})
    outputs.append(fig_robustness(curve, out_dir / "fig_09_robustness.png"))
    from countershift.evaluation.metrics import summarize

    summarize(index_df).to_csv(out_dir / "table_01_summary.csv", index=False)
    return outputs
