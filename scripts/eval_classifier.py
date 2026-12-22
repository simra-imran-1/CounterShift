"""Check the saved style classifier on held-out fights (run train_classifier.py first).

    python scripts/eval_classifier.py
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from countershift.modeling.dataset import CorpusBuilder
from countershift.modeling.evaluate_model import evaluate
from countershift.modeling.style_classifier import SupervisedClassifier


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--corpus", default="assets/data/corpus_v1.2.0.csv")
    p.add_argument("--model", default="assets/models/style_classifier.joblib")
    a = p.parse_args()
    _, test = CorpusBuilder.split_by_fight(CorpusBuilder.load(Path(a.corpus)))
    features, y, _ = CorpusBuilder.training_view(test)
    model = SupervisedClassifier.load(a.model)
    pred = model.model.predict(model.normaliser.transform_array(features.to_numpy()))
    print(json.dumps(evaluate(y, pred), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
