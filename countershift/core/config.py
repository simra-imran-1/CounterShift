"""Hierarchical, typed-ish configuration.

WHY THIS EXISTS
    Every tuning number in CounterShift (speeds, HP, AI thresholds, learning rates,
    evaluation settings) lives in YAML under ``configs/``. Nothing is hardcoded in
    gameplay code. That buys us:
      * one knob to flip for the demo vs. the experiment,
      * reproducible runs (the resolved config is hashed + saved with results),
      * teammates can tune balance without touching Python.

DESIGN
    ``Config`` is a thin wrapper over nested dicts with dot-access (``cfg.get("boss.max_hp")``),
    safe defaults, and deep-merge so ``configs/base.yaml`` + ``configs/exp_*.yaml`` compose.

IMPLEMENTATION NOTES (left for the build phase)
    * Load YAML with ``yaml.safe_load``; validate against a schema (pydantic v2 or
      a hand-written validator) and fail loudly on unknown keys.
    * ``cfg_hash()`` = blake2b of a canonical JSON dump -> recorded in every run manifest.
    * Keep all values in *seconds / pixels / per-second units*, never per-frame.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any


class Config(Mapping[str, Any]):
    """Read-only nested config with dot-path access."""

    def __init__(self, data: dict[str, Any] | None = None, *, source: str = "<memory>") -> None:
        self._data: dict[str, Any] = data or {}
        self.source = source

    # --- construction -------------------------------------------------------
    @classmethod
    def load(cls, path: str | Path) -> "Config":
        """Load a YAML file into a Config.

        TODO(build): read YAML, coerce, set ``source=str(path)``.
        """
        raise NotImplementedError("Config.load")

    @classmethod
    def load_merged(cls, *paths: str | Path) -> "Config":
        """Deep-merge several YAML files left-to-right (base + experiment overlay)."""
        raise NotImplementedError("Config.load_merged")

    # --- access -------------------------------------------------------------
    def get(self, dotted: str, default: Any = None) -> Any:  # type: ignore[override]
        """Return the value at ``a.b.c`` or ``default``.

        TODO(build): split on '.', walk dicts, return default when missing.
        """
        raise NotImplementedError("Config.get")

    def require(self, dotted: str) -> Any:
        """Like ``get`` but raise ``KeyError`` (with the full path) when missing."""
        raise NotImplementedError("Config.require")

    def section(self, dotted: str) -> "Config":
        """Return a sub-tree as its own Config (for handing to a subsystem)."""
        raise NotImplementedError("Config.section")

    def with_overrides(self, overrides: Mapping[str, Any]) -> "Config":
        """Return a copy with ``{"boss.max_hp": 500}`` style overrides applied."""
        raise NotImplementedError("Config.with_overrides")

    # --- reproducibility ----------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        raise NotImplementedError("Config.to_dict")

    def cfg_hash(self) -> str:
        """Stable hash of the resolved config — printed in every run manifest."""
        raise NotImplementedError("Config.cfg_hash")

    # --- Mapping protocol ---------------------------------------------------
    def __getitem__(self, key: str) -> Any:
        raise NotImplementedError

    def __iter__(self) -> Iterator[str]:
        raise NotImplementedError

    def __len__(self) -> int:
        raise NotImplementedError

    def __repr__(self) -> str:
        return f"Config(source={self.source!r}, keys={sorted(self._data)})"


def load_config(name: str = "base") -> Config:
    """Convenience: load ``configs/<name>.yaml`` relative to the repo root."""
    raise NotImplementedError("load_config")
