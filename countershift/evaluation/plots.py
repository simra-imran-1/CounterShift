"""The three figures required by the project proposal."""

from pathlib import Path

import pandas as pd


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches="tight")
    import matplotlib.pyplot as plt
    plt.close(fig)
    return path


def build_all(index_df: pd.DataFrame, out_dir: Path, training=None, adaptation=None) -> list[Path]:
    """Write win-rate, fight-duration, and adaptation-speed graphs."""
    import matplotlib.pyplot as plt

    out_dir.mkdir(parents=True, exist_ok=True)
    valid = index_df[index_df.get("aborted", False) == False].copy() if "aborted" in index_df else index_df.copy()
    combat = valid[valid["bot"] != "shifter"] if "bot" in valid else valid
    outputs = []

    win = combat.assign(win=combat["outcome"].eq("boss_win")).groupby(["policy", "bot"], as_index=False)["win"].mean()
    table = win.pivot(index="policy", columns="bot", values="win")
    fig, ax = plt.subplots(figsize=(8, 5))
    image = ax.imshow(table.fillna(0), vmin=0, vmax=1, aspect="auto", cmap="viridis")
    ax.set(xticks=range(len(table.columns)), xticklabels=table.columns,
           yticks=range(len(table.index)), yticklabels=table.index,
           title="Boss win rate", xlabel="Bot", ylabel="Policy")
    fig.colorbar(image, ax=ax, label="win rate")
    outputs.append(_save(fig, out_dir / "win_rate.png"))

    fig, ax = plt.subplots(figsize=(8, 5))
    combat.boxplot(column="duration", by=["policy", "bot"], ax=ax, rot=60)
    ax.set_title("Fight duration"); fig.suptitle(""); ax.set_ylabel("seconds")
    outputs.append(_save(fig, out_dir / "fight_duration.png"))

    fig, (speed_ax, damage_ax) = plt.subplots(1, 2, figsize=(11, 5))
    plotted = False
    if training is not None and not training.empty:
        training = training.copy()
        training["damage_difference"] = training["boss_dmg"] / training["player_max_hp"] - training["player_dmg"] / training["boss_max_hp"]
        damage_ax.plot(training["fight_idx"], training["damage_difference"].rolling(10, min_periods=1).mean(), label="Q-learning damage difference")
        damage_ax.set(title="Training damage difference", xlabel="training fight", ylabel="damage difference")
        plotted = True
    shifter = adaptation if adaptation is not None else (valid[valid.get("bot", "") == "shifter"] if "bot" in valid else pd.DataFrame())
    if not shifter.empty and "adaptation_seconds" in shifter:
        grouped = shifter.groupby("policy", as_index=False)["adaptation_seconds"].mean()
        speed_ax.bar(grouped["policy"], grouped["adaptation_seconds"])
        speed_ax.set(title="Style-switch response", xlabel="policy", ylabel="seconds")
        plotted = True
    if not plotted:
        speed_ax.text(0.5, 0.5, "No adaptation trace available", ha="center", va="center")
    if training is None or training.empty:
        damage_ax.text(0.5, 0.5, "No training trace available", ha="center", va="center")
    fig.suptitle("Adaptation speed")
    outputs.append(_save(fig, out_dir / "adaptation_speed.png"))
    from countershift.evaluation.metrics import summarize
    summarize(valid).to_csv(out_dir / "summary.csv", index=False)
    return outputs
