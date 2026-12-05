#!/usr/bin/env bash
# Pre-commit sanity: what CI would run, but locally and fast.
# Usage: ./scripts/dev_check.sh
set -euo pipefail

cd "$(dirname "$0")/.."

echo "== ruff (lint) =="
ruff check countershift tests || true

echo "== mypy (types, advisory during skeleton) =="
mypy countershift || true

echo "== pytest =="
pytest -q

echo "== import smoke test (no pygame needed) =="
python - <<'PY'
import importlib, pathlib, sys
mods = []
for p in pathlib.Path("countershift").rglob("*.py"):
    if "render" in p.parts:
        continue          # render needs pygame
    mods.append(str(p.with_suffix("")).replace("/", ".").removesuffix(".__init__"))
       # note: __init__ handled below
bad = []
for m in [m for m in mods if not m.endswith("__init__")]:
    try:
        importlib.import_module(m)
    except Exception as exc:                     # noqa: BLE001
        bad.append(f"{m}: {type(exc).__name__}: {exc}")
if bad:
    print("FAILED IMPORTS:"); print("\n".join(bad)); sys.exit(1)
print(f"ok: {len(mods)} modules import cleanly (pygame-free)")
PY

echo "== all good =="
