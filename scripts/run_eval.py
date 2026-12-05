"""Run the full evaluation sweep and regenerate every report figure.

    python scripts/run_eval.py                       # base sweep, 20 seeds
    python scripts/run_eval.py --seeds 5 --workers 4 # quick smoke sweep

Outputs: data/sweeps/<run_id>/{index.csv,summary.csv}, reports/figures/*.png

TODO(build): build a SweepSpec from config + args, run it, summarise, plot.
This script is the one that must finish in under a couple of minutes — it is run
often, and slowness here is what stops people from checking their own work.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--no-figures", action="store_true")
    args = parser.parse_args()
    raise NotImplementedError(f"run_eval: implement with evaluation/ (M10) ({args.seeds} seeds)")


if __name__ == "__main__":
    sys.exit(main())
