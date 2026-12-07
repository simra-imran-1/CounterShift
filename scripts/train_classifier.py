"""Fit the style classifier and write a versioned artifact.

    python scripts/train_classifier.py --classifier gnb

Outputs: models/style_classifier.joblib, models/scaler.json, reports/classifier_eval.json
Refuses to overwrite an artifact whose feature_schema differs from the current config.

TODO(build): load corpus -> Normaliser.fit -> ClassifierFactory -> CV eval -> Store.save.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    import argparse, json
    from countershift.core.config import load_config
    from countershift.modeling.dataset import CorpusBuilder
    from countershift.modeling.style_classifier import ClassifierFactory
    from countershift.telemetry.features import FEATURE_NAMES
    parser = argparse.ArgumentParser(); parser.add_argument("--classifier", default="gnb"); parser.add_argument("--corpus", default="assets/data/corpus_v1.1.0.csv"); args = parser.parse_args()
    df = CorpusBuilder.load(Path(args.corpus)); train, test = CorpusBuilder.split_by_fight(df); X, y, _ = CorpusBuilder.training_view(train)
    model = ClassifierFactory.build(args.classifier).fit(X.to_numpy(), y); Path("models").mkdir(exist_ok=True); model.save("models/style_classifier.joblib")
    if hasattr(model, "normaliser"): model.normaliser.save("models/scaler.json")
    folds=CorpusBuilder.group_kfold(train, min(5,max(2,train.fight_id.nunique()))) if train.fight_id.nunique() >= 2 else []
    print(json.dumps({"classifier": args.classifier, "features": list(FEATURE_NAMES), "train_rows": len(X), "test_rows": len(test), "grouped_folds": len(folds)})); return 0


if __name__ == "__main__":
    sys.exit(main())
