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

STATUS: implemented corpus builder.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from countershift.telemetry.features import FEATURE_NAMES

ARCHETYPE_TO_STYLE = {
    "berserker": "aggressive",
    "turtle": "defensive",
    "opportunist": "hit_and_run",
    "balanced": "unknown",
    "random": "unknown",
    "noisy_human": "unknown",
}
CORPUS_COLUMNS = (
    "fight_id",
    "seed",
    "bot_kind",
    "archetype",
    "style_label",
    "label_ambiguous",
    "alpha",
    "boss_policy",
    "t_window",
    *FEATURE_NAMES,
)


@dataclass(frozen=True)
class CorpusSpec:
    seed: int = 0
    n_fights: int = 400
    fight_seconds: float = 45.0
    archetypes: tuple[str, ...] = ("berserker", "turtle", "opportunist", "balanced")
    blend_max: float = 0.5
    boss_policies: tuple[str, ...] = (
        "static_chase",
        "static_ranged",
        "static_shield",
        "static_slam",
        "adaptive_rule",
        "q_learning",
    )
    jitter: bool = True
    warmup_exclude_seconds: float = 4.0
    classify_interval: float = 0.5
    min_windows_per_fight: int = 4
    difficulty: str = "medium"


class CorpusBuilder:
    """Generate labelled windows by running the simulation headlessly.

    Corpus operations:
        * ``build(spec) -> pd.DataFrame`` one row per window with ground-truth columns:
            fight_id, seed, archetype, style_label, boss_policy, t_window,
            <FEATURE_NAMES...>, and *not* the outcome (no leakage).
        * ``write_parquet`` to ``assets/data/corpus_v<schema>.parquet``
        * ``split_by_fight(df, test_frac=0.25)`` -> (train, test) with NO fight overlap
    """

    def build(self, spec: CorpusSpec, runner=None) -> pd.DataFrame:
        if runner is None:
            raise ValueError("CorpusBuilder.build requires a headless fight runner")
        rows = []
        for i in range(spec.n_fights):
            rows.extend(runner.run_fight(spec, i))
        frame = pd.DataFrame(rows, columns=CORPUS_COLUMNS)
        return frame

    @staticmethod
    def split_by_fight(
        df: pd.DataFrame, test_frac: float = 0.25, seed: int = 0
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        if df.empty:
            return df.copy(), df.copy()
        groups = df.groupby("fight_id", sort=True)["style_label"].first().reset_index()
        rng = __import__("numpy").random.default_rng(seed)
        train_ids, test_ids = [], []
        for _style, group in groups.groupby("style_label"):
            ids = group.fight_id.to_numpy().copy()
            rng.shuffle(ids)
            cut = (
                max(1, min(len(ids) - 1, round(len(ids) * (1 - test_frac))))
                if len(ids) > 1
                else len(ids)
            )
            train_ids.extend(ids[:cut])
            test_ids.extend(ids[cut:])
        train = df[df.fight_id.isin(train_ids)].copy()
        test = df[df.fight_id.isin(test_ids)].copy()
        assert set(train.fight_id).isdisjoint(set(test.fight_id))
        return train.reset_index(drop=True), test.reset_index(drop=True)

    @staticmethod
    def load(path: Path) -> pd.DataFrame:
        if path.suffix.lower() == ".parquet":
            return pd.read_parquet(path)
        return pd.read_csv(path)

    @staticmethod
    def from_logs(root: Path) -> pd.DataFrame:
        import json

        rows = []
        for samples in root.rglob("samples.csv"):
            manifest = samples.parent / "manifest.json"
            meta = json.loads(manifest.read_text()) if manifest.exists() else {}
            frame = pd.read_csv(samples)
            for _, value in frame.iterrows():
                row = {
                    "fight_id": meta.get("fight_id", samples.parent.name),
                    "seed": meta.get("seed", 0),
                    "bot_kind": meta.get("player_kind", "human"),
                    "archetype": meta.get("archetype", "balanced"),
                    "style_label": meta.get("style_true", "unknown") or "unknown",
                    "label_ambiguous": not bool(meta.get("style_true")),
                    "alpha": meta.get("alpha", 0.0),
                    "boss_policy": meta.get("policy", "unknown"),
                    "t_window": value.get("t", 0.0),
                }
                row.update({name: value.get(name, 0.0) for name in FEATURE_NAMES})
                rows.append(row)
        return pd.DataFrame(rows, columns=CORPUS_COLUMNS)

    @staticmethod
    def write(df: pd.DataFrame, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if path.suffix.lower() == ".parquet":
                df.to_parquet(path, index=False)
            else:
                df.to_csv(path, index=False)
        except ImportError:
            fallback = path.with_suffix(".csv")
            df.to_csv(fallback, index=False)
            return fallback
        return path

    @staticmethod
    def training_view(df):
        # Unknown is the deliberate out-of-distribution bucket. It is useful
        # in the corpus report, but is not one of the three trained classes.
        clean = df[
            ~df.get("label_ambiguous", False)
            & df["style_label"].astype(str).isin(
                ("aggressive", "defensive", "hit_and_run")
            )
        ].copy()
        # Older hand-built corpora and pre-1.2 artifacts do not contain the
        # intent features.  Missing values mean "no observed evidence" for
        # these bounded ratios, so zero-fill them at this compatibility seam.
        for name in FEATURE_NAMES:
            if name not in clean.columns:
                clean[name] = 0.0
        return (
            clean[list(FEATURE_NAMES)],
            clean["style_label"].to_numpy(),
            clean["fight_id"].to_numpy(),
        )

    @staticmethod
    def class_balance(df):
        return df["style_label"].value_counts().to_dict()

    @staticmethod
    def evaluation_slices(df):
        return {
            "clean_bots": df[~df.label_ambiguous],
            "blended": df[df.bot_kind == "blended"],
            "noisy_human": df[df.bot_kind == "noisy_human"],
            "random": df[df.bot_kind == "random"],
        }

    @staticmethod
    def group_kfold(df, n_splits=5, seed=0):
        from sklearn.model_selection import GroupKFold

        groups = df["fight_id"].to_numpy()
        splitter = GroupKFold(n_splits=n_splits)
        return list(splitter.split(df, groups=groups))
