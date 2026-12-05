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
    raise NotImplementedError("train_classifier: implement with modeling/ (M7)")


if __name__ == "__main__":
    sys.exit(main())
