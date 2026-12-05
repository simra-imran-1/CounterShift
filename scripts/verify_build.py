"""Confirm this folder really is the latest build — by CONTENT, not by file names.

    python scripts/verify_build.py           exit 0 = current, 1 = stale

WHY THIS EXISTS
    An update that only adds new files and leaves existing ones untouched still *looks*
    successful: every file is present, nothing is obviously wrong, and the push goes out.
    That happened once. Presence is not freshness, so this checks for specific strings that
    only exist in the current build.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# (file, marker that must be present, human name for the feature)
CHECKS: list[tuple[str, str, str]] = [
    ("scripts/doctor.py", "Fingerprint the build by FEATURES", "doctor fingerprints by feature"),
    ("docs/08_roadmap.md", "Playable fight** \u2705", "roadmap marks M2 done"),
    ("README.md", "M2 (playable fight) is complete", "README points at the playtest log"),
    ("docs/M2_playtest_log.md", "Session 1", "M2 playtest log exists"),
    ("docs/issues/M2_playable_fight.md", "closed on the area owner", "M2 issue closed"),
    ("countershift/render/hud.py", "MODE_HINTS", "teaching HUD"),
    ("configs/base.yaml", "target_seconds", "difficulty presets"),
    ("scripts/calibrate_difficulty.py", "measure", "difficulty calibrator"),
]


def main() -> int:
    stale: list[str] = []
    for rel, marker, label in CHECKS:
        path = ROOT / rel
        if not path.exists():
            stale.append(f"missing: {rel}  ({label})")
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            stale.append(f"unreadable: {rel}")
            continue
        if marker not in text:
            stale.append(f"out of date: {rel}  ({label})")

    if not stale:
        print(f"OK: all {len(CHECKS)} build checks passed — this is the current build.")
        return 0

    print(f"STALE: {len(stale)} of {len(CHECKS)} checks failed:\n")
    for line in stale:
        print(f"  - {line}")
    print("\nThese files exist but are older versions. The update did not overwrite them.")
    print("Run FINISH_UPDATE.bat again with the word FORCE to replace them:")
    print("    FINISH_UPDATE.bat force")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
