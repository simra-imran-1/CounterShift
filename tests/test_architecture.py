"""Enforce the dependency rules from docs/06_architecture.md.

These are the invariants that keep the project honest. The ``modeling`` -> ``policy``
ban in particular prevents the classifier from secretly learning the boss's own mode,
which would invalidate the project's central claim.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PKG = REPO_ROOT / "countershift"

# package -> modules it must never import (by top-level package name)
FORBIDDEN = {
    "core": {
        "entities",
        "combat",
        "telemetry",
        "modeling",
        "policy",
        "play",
        "render",
        "evaluation",
    },
    "entities": {"combat", "telemetry", "modeling", "policy", "play", "render", "evaluation"},
    "combat": {"modeling", "policy", "play", "render", "evaluation"},
    "telemetry": {"policy", "play", "render", "evaluation"},
    "modeling": {"policy", "play", "render", "evaluation"},
    "policy": {"render"},
    "play": {"render"},
}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module.startswith("countershift."):
                names.add(node.module.split(".")[1])
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("countershift."):
                    names.add(alias.name.split(".")[1])
    return names


@pytest.mark.parametrize("package,banned", sorted(FORBIDDEN.items()))
def test_no_forbidden_imports(package: str, banned: set[str]) -> None:
    pkg_dir = PKG / package
    if not pkg_dir.exists():
        pytest.skip(f"{package} not implemented yet")
    offenders = []
    for py in pkg_dir.rglob("*.py"):
        bad = _imports(py) & banned
        if bad:
            offenders.append(f"{py.relative_to(REPO_ROOT)} imports {sorted(bad)}")
    assert not offenders, "Layering violation:\n" + "\n".join(offenders)


def test_only_render_imports_pygame() -> None:
    """pygame must never leak into the simulation, or headless mode breaks."""
    offenders = []
    for py in PKG.rglob("*.py"):
        if "render" in py.parts or py.name == "__main__.py":
            continue
        if "pygame" in _raw_imports(py):
            offenders.append(str(py.relative_to(REPO_ROOT)))
    assert not offenders, f"pygame imported outside render/: {offenders}"


def _raw_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module.split(".")[0])
    return out


def test_only_clock_and_app_import_time() -> None:
    """Wall-clock access must go through core/clock.py so the sim stays deterministic."""
    allowed = {
        "clock.py",
        "app.py",
        "logging.py",
        "logger.py",
        "harness.py",
        "store.py",
        "replay.py",
        "__main__.py",
    }
    offenders = []
    for py in PKG.rglob("*.py"):
        if py.name in allowed:
            continue
        if "time" in _raw_imports(py):
            offenders.append(str(py.relative_to(REPO_ROOT)))
    assert not offenders, f"Direct time import outside clock/app: {offenders}"
