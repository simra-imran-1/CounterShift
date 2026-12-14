"""Generate the labelled training corpus for the style classifier.

    python scripts/make_corpus.py --fights 400

Writes assets/data/corpus_v<schema>.parquet. Takes a few minutes; run it once per
feature-schema change, not per training run.

TODO(build): CorpusSpec -> CorpusBuilder -> parquet. Print the class balance — if
HIT_AND_RUN is under ~15% of rows, raise blend_max or the model will ignore it.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    from countershift.core.config import load_config
    from countershift.modeling.dataset import CorpusBuilder, CorpusSpec
    from countershift.play.corpus import SimulatedCorpusRunner

    parser = argparse.ArgumentParser()
    parser.add_argument("--fights", type=int, default=400)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", default="assets/data")
    parser.add_argument("--config", default="base")
    parser.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=None)
    args = parser.parse_args()
    cfg = load_config(args.config)
    cfg = cfg.with_difficulty(args.difficulty)
    spec = CorpusSpec(
        seed=args.seed,
        n_fights=args.fights,
        fight_seconds=float(cfg.get("modeling.corpus.fight_seconds", 45)),
        blend_max=float(cfg.get("modeling.corpus.blend_max", 0.5)),
        jitter=bool(cfg.get("modeling.corpus.jitter", True)),
        difficulty=args.difficulty or cfg.get("difficulty.default", "medium"),
    )
    frame = CorpusBuilder().build(spec, SimulatedCorpusRunner(cfg))
    schema = cfg.get("meta.feature_schema", "1.2.0")
    out = Path(args.out) / f"corpus_v{schema}.parquet"
    written = CorpusBuilder.write(frame, out)
    print(f"wrote {written}")
    print(frame["style_label"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
