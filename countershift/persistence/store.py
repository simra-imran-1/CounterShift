"""Persistence: versioned, validated artifacts for models and learned policy state.

WHY THIS EXISTS
    Learned state is the project's most fragile asset. A Q-table trained against a
    particular feature definition is meaningless if the features change. So every saved
    artifact carries a version triple and loads refuse politely:

        { "artifact": "q_table", "version": "0.3.0",
          "feature_schema": "1.2.0", "config_hash": "...",
          "created": "2026-11-xxT..Z", "payload": {...} }

    Load policy: mismatch on ``feature_schema`` -> hard error (silently using a stale
    table produces nonsense the report would then present as a result).
    Mismatch on ``config_hash`` -> warning (tuning changed, learned values may be stale).

ARTIFACTS
    models/style_classifier.joblib     fitted classifier + its labels
    models/scaler.json                 frozen normaliser stats
    models/q_table.json                Q table + epsilon schedule + fight counter
    models/bandit.json                 counts + means per (style, mode)
    models/registry.json               index of all artifacts + their versions

STATUS: STUB — schema agreed, bodies pending.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ARTIFACT_VERSION = "0.3.0"


@dataclass
class ArtifactEnvelope:
    artifact: str
    version: str = ARTIFACT_VERSION
    feature_schema: str = ""
    config_hash: str = ""
    created: str = ""
    payload: dict[str, Any] = field(default_factory=dict)


class Store:
    """Reads/writes artifact envelopes and validates versions.

    TODO(build):
        * ``save(name, payload, feature_schema, config_hash)`` -> atomic write
        * ``load(name, expect_schema)`` -> envelope, or raise SchemaMismatch
        * ``exists(name)``, ``list()``, ``describe()``
        * joblib for sklearn objects (never pickle raw, joblib handles numpy better)
        * always write to .tmp then os.replace
    """

    def __init__(self, root: Path | str = "models") -> None:
        self.root = Path(root)

    def save(
        self,
        name: str,
        payload: dict,
        *,
        feature_schema: str,
        config_hash: str,
        binary: bool = False,
    ) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / name
        env = ArtifactEnvelope(
            name,
            feature_schema=feature_schema,
            config_hash=config_hash,
            created=datetime.now(timezone.utc).isoformat(),
            payload=payload,
        )
        tmp = path.with_suffix(path.suffix + ".tmp")
        if binary:
            import joblib

            joblib.dump(env, tmp)
        else:
            tmp.write_bytes(json.dumps(env.__dict__, default=str).encode("utf-8"))
        os.replace(tmp, path)
        return path

    def load(self, name: str, *, expect_schema: str | None = None) -> ArtifactEnvelope:
        path = self.root / name
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            env = ArtifactEnvelope(**data)
        except (UnicodeDecodeError, json.JSONDecodeError):
            import joblib

            env = joblib.load(path)
            if not isinstance(env, ArtifactEnvelope):
                raise ValueError(f"invalid artifact envelope: {path}") from None
        if expect_schema and env.feature_schema != expect_schema:
            raise SchemaMismatchError(f"expected {expect_schema}, got {env.feature_schema}")
        return env

    def exists(self, name: str) -> bool:
        return (self.root / name).exists()

    def list(self) -> list[str]:
        return (
            sorted(path.name for path in self.root.iterdir() if path.is_file())
            if self.root.exists()
            else []
        )

    def describe(self, name: str) -> dict[str, Any]:
        env = self.load(name)
        return {
            "artifact": env.artifact,
            "version": env.version,
            "feature_schema": env.feature_schema,
            "config_hash": env.config_hash,
            "created": env.created,
        }


class SchemaMismatchError(RuntimeError):
    """Raised when a saved artifact was produced under a different feature schema."""
