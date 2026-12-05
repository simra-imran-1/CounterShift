"""The demo clip, as a script: same bot, N sequential fights, learner persists.

    python scripts/run_learning_curve.py --policy q_learning --bot rusher --fights 30

Outputs: reports/curve_<policy>_<bot>.png and a CSV of per-fight results.
This generates fig_02 — the single figure that proves the project's thesis.

TODO(build): LearningCurveRunner -> metrics -> plots.fig_learn_curve.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    raise NotImplementedError("run_learning_curve: implement with evaluation/ (M10)")


if __name__ == "__main__":
    sys.exit(main())
