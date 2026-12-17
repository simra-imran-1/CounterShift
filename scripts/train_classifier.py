"""Fit the style classifier and write a versioned artifact.

    python scripts/train_classifier.py --classifier gnb

Outputs: assets/models/style_classifier.joblib, assets/models/scaler.json, reports/classifier_eval.json
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    import argparse
    import json

    from countershift.core.config import load_config
    from countershift.modeling.dataset import CorpusBuilder
    from countershift.modeling.evaluate_model import evaluate, robustness_curve
    from countershift.modeling.style_classifier import ClassifierFactory
    from countershift.telemetry.features import FEATURE_NAMES, FeatureVector

    parser = argparse.ArgumentParser()
    parser.add_argument("--classifier", default="gnb", choices=["gnb"])
    parser.add_argument("--corpus", default="assets/data/corpus_v1.2.0.csv")
    parser.add_argument("--config", default="base")
    parser.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=None)
    args = parser.parse_args()
    cfg = load_config(args.config).with_difficulty(args.difficulty)
    df = CorpusBuilder.load(Path(args.corpus))
    train, test = CorpusBuilder.split_by_fight(df)
    features, y, _ = CorpusBuilder.training_view(train)
    model = ClassifierFactory.build(
        args.classifier, cfg.with_overrides({"modeling.allow_unfitted": True})
    ).fit(features.to_numpy(), y)
    folds = (
        CorpusBuilder.group_kfold(train, min(5, max(2, train.fight_id.nunique())))
        if train.fight_id.nunique() >= 2
        else []
    )
    values = test[list(FEATURE_NAMES)].to_numpy(dtype=float)
    predictions = [
        model.predict(
            FeatureVector(dict(zip(FEATURE_NAMES, row, strict=False)), 0.0, 1.0, 20)
        ).style.value
        for row in values
    ]
    test_clean = test[
        (~test.get("label_ambiguous", False))
        & test["style_label"].astype(str).isin(("aggressive", "defensive", "hit_and_run"))
    ].copy()
    values = test_clean[list(FEATURE_NAMES)].to_numpy(dtype=float)
    predictions = [
        model.predict(
            FeatureVector(dict(zip(FEATURE_NAMES, row, strict=False)), 0.0, 1.0, 20)
        ).style.value
        for row in values
    ]
    report = evaluate(test_clean.style_label.to_numpy(), predictions) if len(test_clean) else {}
    report["classifier"] = args.classifier
    report["features"] = list(FEATURE_NAMES)
    report["train_rows"] = len(features)
    report["test_rows"] = len(test_clean)
    report["grouped_folds"] = len(folds)
    Path("reports").mkdir(exist_ok=True)
    if len(test_clean):
        robustness = robustness_curve(model, test_clean, [0.0, 0.01, 0.05, 0.20], seed=0)
        robustness.to_csv("reports/classifier_robustness.csv", index=False)
        report["robustness"] = robustness.to_dict(orient="records")
    Path("reports/classifier_eval.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))
    recalls = [report.get("per_class", {}).get(label, {}).get("recall", 0.0)
               for label in ("aggressive", "defensive", "hit_and_run")]
    noise_accuracy = next(
        (
            row["accuracy"]
            for row in report.get("robustness", [])
            if abs(float(row.get("noise", -1.0)) - 0.01) < 1e-9
        ),
        0.0,
    )
    if (
        report.get("accuracy", 0.0) < 0.90
        or noise_accuracy < 0.90
        or any(recall < 0.85 for recall in recalls)
    ):
        print("classifier validation failed; existing model artifacts were preserved", file=sys.stderr)
        return 1
    Path("assets/models").mkdir(parents=True, exist_ok=True)
    model.save("assets/models/style_classifier.joblib")
    if hasattr(model, "normaliser"):
        model.normaliser.save("assets/models/scaler.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
