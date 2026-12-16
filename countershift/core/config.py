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

    Values keep their *units* as written in the YAML: seconds, pixels, hp, degrees.
    Nothing here converts them — that happens at the geometry boundary.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import yaml


def _deep_merge(base: dict, overlay: dict) -> dict:
    """Merge ``overlay`` into ``base`` (returns a new dict). Overlay wins."""
    out = copy.deepcopy(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


class Config(Mapping[str, Any]):
    """Read-only nested config with dot-path access."""

    def __init__(self, data: dict[str, Any] | None = None, *, source: str = "<memory>") -> None:
        self._data: dict[str, Any] = data or {}
        self.source = source

    # --- construction -------------------------------------------------------
    @classmethod
    def load(cls, path: str | Path) -> Config:
        """Load a YAML file into a Config."""
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"config not found: {p}")
        with p.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        if not isinstance(data, dict):
            raise ValueError(f"{p} must contain a YAML mapping at the top level")
        return cls(data, source=str(p))

    @classmethod
    def load_merged(cls, *paths: str | Path) -> Config:
        """Deep-merge several YAML files left-to-right (base + experiment overlay)."""
        if not paths:
            raise ValueError("load_merged needs at least one path")
        merged: dict[str, Any] = {}
        sources: list[str] = []
        for path in paths:
            p = Path(path)
            with p.open("r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh) or {}
            if not isinstance(data, dict):
                raise ValueError(f"{p} must contain a YAML mapping at the top level")
            merged = _deep_merge(merged, data)
            sources.append(str(p))
        result = cls(merged, source=" + ".join(sources))
        if len(paths) > 1:
            unknown = result.validate(Config.load(paths[0]))
            if unknown:
                raise ValueError("unknown configuration keys: " + ", ".join(sorted(unknown)))
        return result

    # --- access -------------------------------------------------------------
    def get(self, dotted: str, default: Any = None) -> Any:  # type: ignore[override]
        """Return the value at ``a.b.c`` or ``default`` when the path is absent."""
        node: Any = self._data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def require(self, dotted: str) -> Any:
        """Like ``get`` but raise ``KeyError`` (naming the full path) when missing."""
        sentinel = object()
        value = self.get(dotted, sentinel)
        if value is sentinel:
            raise KeyError(f"missing config value: {dotted!r} (source: {self.source})")
        return value

    def section(self, dotted: str) -> Config:
        """Return a sub-tree as its own Config (for handing to a subsystem)."""
        value = self.require(dotted)
        if not isinstance(value, dict):
            raise TypeError(f"{dotted!r} is a {type(value).__name__}, not a section")
        return Config(value, source=f"{self.source}:{dotted}")

    def with_overrides(self, overrides: Mapping[str, Any]) -> Config:
        """Return a copy with ``{"boss.max_hp": 500}`` style overrides applied."""
        data = copy.deepcopy(self._data)
        for dotted, value in overrides.items():
            node = data
            parts = dotted.split(".")
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            node[parts[-1]] = value
        return Config(data, source=f"{self.source}+overrides")

    def with_difficulty(self, name: str | None = None) -> Config:
        """Return a copy with the named balance preset resolved into live stats."""
        difficulty = self.get("difficulty", {}) or {}
        presets = difficulty.get("presets", {}) or {}
        selected = name or difficulty.get("default", "medium")
        if selected not in presets:
            valid = ", ".join(sorted(presets)) or "<none>"
            raise ValueError(f"unknown difficulty {selected!r}; valid difficulties: {valid}")
        preset = presets[selected]
        return self.with_overrides(
            {
                "difficulty.selected": selected,
                "boss.max_hp": preset["boss_hp"],
                "player.max_hp": preset["player_hp"],
            }
        )

    def validate(self, reference: Config | Mapping[str, Any] | None = None) -> list[str]:
        """Return unknown dotted keys relative to a reference configuration."""
        if reference is None:
            reference = Config.load(repo_root() / "configs" / "base.yaml")
        expected = reference.to_dict() if isinstance(reference, Config) else dict(reference)
        unknown: list[str] = []

        def walk(node: Any, template: Any, prefix: str) -> None:
            if not isinstance(node, dict) or not isinstance(template, dict):
                return
            for key, value in node.items():
                path = f"{prefix}.{key}" if prefix else str(key)
                if key not in template:
                    unknown.append(path)
                else:
                    walk(value, template[key], path)

        walk(self._data, expected, "")
        return unknown

    # --- reproducibility ----------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)

    def cfg_hash(self) -> str:
        """Stable hash of the resolved config — printed in every run manifest."""
        blob = json.dumps(self._data, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.blake2b(blob.encode("utf-8"), digest_size=16).hexdigest()

    # --- Mapping protocol ---------------------------------------------------
    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __repr__(self) -> str:
        return f"Config(source={self.source!r}, keys={sorted(self._data)})"


def repo_root() -> Path:
    """Repository root, derived from this file's location."""
    return Path(__file__).resolve().parents[2]


def load_config(name: str = "base") -> Config:
    """Convenience: load ``configs/<name>.yaml`` relative to the repo root."""
    filename = name if name.endswith((".yaml", ".yml")) else f"{name}.yaml"
    return Config.load(repo_root() / "configs" / filename)
