"""Generate the labelled training corpus for the style classifier.

    python scripts/make_corpus.py --fights 400

Writes assets/data/corpus_v<schema>.parquet. Takes a few minutes; run it once per
feature-schema change, not per training run.

TODO(build): CorpusSpec -> CorpusBuilder -> parquet. Print the class balance — if
HIT_AND_RUN is under ~15% of rows, raise blend_max or the model will ignore it.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    raise NotImplementedError("make_corpus: implement with modeling/dataset.py (M7)")


if __name__ == "__main__":
    sys.exit(main())
