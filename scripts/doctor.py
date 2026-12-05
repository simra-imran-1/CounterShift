"""Is this copy of CounterShift the right one, and can it run?

    python scripts/doctor.py

Run this first whenever something looks off. It answers the three questions that
actually cause trouble: which build am I on, can it import, and does a fight run.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OK, BAD, WARN = "[ ok ]", "[FAIL]", "[warn]"


def build_stamp() -> tuple[str, str, str]:
    """(version, commit, build name) — the commit is what identifies the build."""
    sys.path.insert(0, str(ROOT))
    import countershift

    version = getattr(countershift, "__version__", "unknown")

    commit = "no .git (zip copy)"
    try:
        commit = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=5,
        ).stdout.strip() or commit
    except Exception:
        pass

    # How the deps are split tells us which generation of the build this is.
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    if "\nplay = [" in pyproject and 'dependencies = [\n    "pyyaml>=6.0",\n]' in pyproject:
        build = "slim (play extra, 2 packages)"
    else:
        build = "OLD (heavy deps, ~100 MB install)"
    return version, commit, build


def main() -> int:
    problems: list[str] = []
    warns: list[str] = []

    print("\nCounterShift doctor\n" + "=" * 46)
    print(f"folder   {ROOT}")

    version, commit, build = build_stamp()
    print(f"version  {version}")
    print(f"commit   {commit}")
    print(f"build    {build}")
    if build.startswith("OLD"):
        problems.append('this build predates the slimmed deps — update it, or install with '
                        '`pip install pygame pyyaml` instead of `[dev]`')

    print(f"python   {sys.version.split()[0]}  ({sys.executable})")
    if sys.version_info < (3, 10):
        problems.append("Python 3.10+ required")
    if ".venv" not in sys.executable and "venv" not in sys.executable:
        warns.append("not running inside .venv — activate it, or you may get the wrong pygame")

    print("\npackages")
    for name in ("yaml", "pygame"):
        try:
            mod = __import__(name)
            print(f"  {OK} {name:8s} {getattr(mod, '__version__', '?')}")
        except ImportError:
            if name == "pygame":
                print(f"  {BAD} pygame   missing — the game cannot open a window")
                problems.append("pygame is not installed:  pip install pygame pyyaml")
            else:
                print(f"  {BAD} yaml     missing — configs will not load")
                problems.append("pyyaml is not installed:  pip install pygame pyyaml")

    print("\nsimulation (no window)")
    try:
        from countershift.core.config import load_config
        from countershift.play.fight import Fight

        from countershift.entities.intent import Intent

        cfg = load_config("base")
        fight = Fight(cfg, seed=1)
        # an idle player: no input, just let the boss do its thing. If this runs and ends,
        # the whole tick pipeline works end to end.
        while not fight.is_over and fight.clock.now < 120:
            fight.step(Intent())
        result = fight.result()
        assert result is not None, "fight never reached an outcome"
        print(f"  {OK} ran a full fight: {result.outcome.value} after {result.duration:.1f}s")
        print(f"       boss hp {cfg.get('boss.max_hp')}, player hp {cfg.get('player.max_hp')}")
    except Exception as exc:  # noqa: BLE001
        print(f"  {BAD} fight failed: {type(exc).__name__}: {exc}")
        problems.append(f"simulation error: {type(exc).__name__}: {exc}")

    if not problems:
        try:
            import pygame  # noqa: F401
            from countershift.render.app import App

            App(load_config("base"), debug_policy=True, seed=1)
            print(f"\n  {OK} window layer builds")
        except Exception as exc:  # noqa: BLE001
            print(f"\n  {BAD} window layer: {type(exc).__name__}: {exc}")
            problems.append(f"render error: {type(exc).__name__}: {exc}")

    print("\n" + "=" * 46)
    if problems:
        print("NOT READY\n")
        for p in problems:
            print(f"  - {p}")
        print("\nTell me the output above and we'll sort it.\n")
        return 1

    for w in warns:
        print(f"{WARN} {w}")
    print("READY. Play it:\n\n    python scripts/run_game.py --bot-demo\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
