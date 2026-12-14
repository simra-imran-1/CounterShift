"""Train and compare all non-rule style classifiers on one corpus split.

The command deliberately keeps artifacts in memory.  Ablation runs must not replace
the classifier used by the playable game or depend on a pre-existing model file.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from countershift.core.config import load_config
from countershift.modeling.dataset import CorpusBuilder, CorpusSpec
from countershift.modeling.evaluate_model import evaluate, leave_one_boss_policy_out
from countershift.modeling.style_classifier import ClassifierFactory
from countershift.play.corpus import SimulatedCorpusRunner
from countershift.telemetry.features import FEATURE_NAMES, FeatureVector


def run_ablation(
    *, config: str = "base", fights: int = 56, seed: int = 0, difficulty: str = "medium"
) -> pd.DataFrame:
    """Return one honest LOBO summary row per classifier."""
    cfg = load_config(config).with_difficulty(difficulty)
    cfg = cfg.with_overrides({"modeling.allow_unfitted": True})
    frame = CorpusBuilder().build(
        CorpusSpec(seed=seed, n_fights=fights, difficulty=difficulty),
        SimulatedCorpusRunner(cfg),
    )
    train, test = CorpusBuilder.split_by_fight(
        frame, float(cfg.get("modeling.corpus.test_frac", 0.25)), seed
    )
    rows: list[dict[str, object]] = []
    for kind in ("gnb", "rf", "kmeans"):
        model = ClassifierFactory.build(kind, cfg).fit(
            CorpusBuilder.training_view(train)[0].to_numpy(),
            CorpusBuilder.training_view(train)[1],
        )
        evaluation_test = test
        if "label_ambiguous" in evaluation_test.columns:
            evaluation_test = evaluation_test[~evaluation_test["label_ambiguous"].astype(bool)]
        features = evaluation_test.reindex(columns=FEATURE_NAMES, fill_value=0.0).to_numpy(
            dtype=float
        )
        if kind == "kmeans":
            predicted = [
                model.predict(
                    FeatureVector(dict(zip(FEATURE_NAMES, row, strict=False)), 0.0, 1.0, 20)
                ).style.value
                for row in features
            ]
        else:
            if hasattr(model, "normaliser"):
                features = model.normaliser.transform_array(features)
            predicted = model.model.predict(features)
        holdout = (
            evaluate(evaluation_test.style_label.to_numpy(), predicted)
            if len(evaluation_test)
            else {}
        )
        lobo = leave_one_boss_policy_out(
            frame, lambda kind=kind: ClassifierFactory.build(kind, cfg), seed=seed
        )
        rows.append(
            {
                "classifier": kind,
                "test_accuracy": holdout.get("accuracy", float("nan")),
                "test_macro_f1": holdout.get("macro_f1", float("nan")),
                "lobo_macro_f1": float(lobo["macro_f1"].mean()) if len(lobo) else float("nan"),
                "lobo_accuracy": float(lobo["accuracy"].mean()) if len(lobo) else float("nan"),
                "lobo_policies": len(lobo),
                "train_rows": len(train),
                "test_rows": len(test),
            }
        )
    return pd.DataFrame(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="base")
    parser.add_argument("--fights", type=int, default=56)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--difficulty", choices=("easy", "medium", "hard"), default="medium")
    parser.add_argument("--out", default="reports/ablation.csv")
    args = parser.parse_args()
    result = run_ablation(
        config=args.config, fights=args.fights, seed=args.seed, difficulty=args.difficulty
    )
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output, index=False)
    print(result.to_string(index=False))
    print(json.dumps({"output": str(output), "rows": len(result)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
