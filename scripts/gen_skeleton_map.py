"""Generate docs/00_skeleton_map.md from the actual tree.

WHY: during the skeleton phase the question is always "what exists, and what is still a
stub?" A generated answer cannot go stale. Re-run after any structural change.

    python scripts/gen_skeleton_map.py
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKIP = {
    ".git",
    "__pycache__",
    ".venv",
    "node_modules",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "build",
    "dist",
}


def scan_modules() -> list[tuple[str, int, int, int]]:
    rows = []
    for p in sorted(ROOT.rglob("*.py")):
        if any(part in SKIP for part in p.parts):
            continue
        src = p.read_text(encoding="utf-8")
        rows.append(
            (
                str(p.relative_to(ROOT)),
                len(src.splitlines()),
                len(re.findall(r"NotImplementedError", src)),
                len(re.findall(r"TODO\(build\)", src)),
            )
        )
    return rows


def scan_docs() -> list[tuple[str, int]]:
    return [
        (str(p.relative_to(ROOT)), len(p.read_text(encoding="utf-8").splitlines()))
        for p in sorted(ROOT.glob("docs/*.md"), key=lambda x: x.name)
    ]


def main() -> int:
    rows, docs = scan_modules(), scan_docs()
    total_lines = sum(r[1] for r in rows)
    total_stubs = sum(r[2] for r in rows)
    total_todos = sum(r[3] for r in rows)

    out: list[str] = [
        "# Skeleton Map",
        "",
        "**Generated from the tree** — regenerate with `python scripts/gen_skeleton_map.py`.",
        "",
        f"- **{len(rows)}** Python modules, **{total_lines}** lines",
        f"- **{total_stubs}** `NotImplementedError` markers, **{total_todos}** `TODO(build)` notes",
        f"- **{len(docs)}** design docs, **{sum(d[1] for d in docs)}** lines",
        "",
        "Every module defines its interface, its invariants, and its implementation notes.",
        "None contain gameplay logic yet. That is the deliverable of this phase.",
        "",
        "## Module inventory",
        "",
        "| Module | Lines | Stubs | Build notes |",
        "|---|---:|---:|---:|",
    ]
    out += [f"| `{p}` | {n} | {s} | {t} |" for p, n, s, t in rows]
    out += ["", "## Design docs", "", "| Doc | Lines |", "|---|---:|"]
    out += [f"| `{d}` | {n} |" for d, n in docs]
    out += [
        "",
        "## Implementation entry points, in order",
        "",
        "| Milestone | First file to open |",
        "|---|---|",
        "| M1 core | `core/config.py` → `clock.py` → `rng.py` → `events.py` → `arena.py` |",
        "| M1 geometry | `utils/geometry.py` (write the tests first) |",
        "| M2 body | `entities/player.py` → `boss.py` |",
        "| M2 modes | `combat/boss_modes.py` → `resolution.py` → `spawn.py` |",
        "| M2 render | `render/app.py` → `arena_view.py` → `theme.py` → `hud.py` |",
        "| M3 observe | `telemetry/window.py` → `features.py` → `behavior_tracker.py` |",
        "| M4 bots | `play/bots.py` |",
        "| M5 classify | `modeling/style_classifier.py` (RuleClassifier + smoothing first) |",
        "| M6 loop | `play/fight.py` → `policy/rule_policy.py` → `policy/guard.py` |",
        "| M7 corpus | `modeling/dataset.py` |",
        "| M8 bandit | `policy/bandit_policy.py` |",
        "| M9 Q-learning | `policy/qlearning.py` |",
        "| M10 eval | `evaluation/harness.py` → `metrics.py` → `plots.py` |",
        "",
    ]
    dest = ROOT / "docs/00_skeleton_map.md"
    dest.write_text("\n".join(out), encoding="utf-8")
    print(
        f"wrote {dest.relative_to(ROOT)}: {len(rows)} modules, "
        f"{total_lines} lines, {total_stubs} stubs"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
