"""Launch the playable build. Thin wrapper so nobody has to remember CLI flags.

    python scripts/run_game.py                 # human vs rule-based adaptive boss
    python scripts/run_game.py --bot rusher    # let a bot play, watch the AI panel

TODO(build): parse args -> countershift.__main__.main(["play", ...]).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    raise NotImplementedError("run_game: implement with render/app.py (M2)")


if __name__ == "__main__":
    sys.exit(main())
