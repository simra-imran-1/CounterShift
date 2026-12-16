"""Deterministic replay of a recorded fight, at any speed.

WHY THIS EXISTS
    Two uses, both valuable:
      1. DEMO: play a headless sweep back at 0.25x with the AI panel visible, so the
         audience sees *why* the boss changed mode without needing a live player.
      2. DEBUG: when a bug only shows up "sometimes", record inputs + seed and re-run
         frame-exactly. Without this, the AI layer is effectively untestable.

WHAT GETS RECORDED
    A replay is (config hash, seed, dt sequence, Intent sequence, policy decisions).
    Recording Intents rather than world states is intentional: it proves the simulation
    is deterministic. If a replayed fight diverges from its recording, that is a bug in
    the sim, and the replay harness is how we catch it.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from countershift.entities.intent import Intent


@dataclass
class ReplayHeader:
    version: str
    cfg_hash: str
    seed: int
    player_kind: str
    policy: str
    feature_schema: str


class ReplayRecorder:
    """Records an input trace while a fight runs.

    TODO(build): attach to the EventBus + Fight; write .jsonl (header + one line/frame).
    """

    def __init__(self) -> None:
        self.header: ReplayHeader | None = None
        self.frames: list[dict] = []

    def start(self, header: ReplayHeader) -> None:
        self.header = header
        self.frames.clear()

    def record(self, t: float, intent: Intent, mode: str) -> None:
        self.frames.append(
            {
                "t": float(t),
                "mode": mode,
                "intent": {
                    "move": list(intent.move),
                    "aim": list(intent.aim),
                    "attack_pressed": intent.attack_pressed,
                    "dodge_pressed": intent.dodge_pressed,
                },
            }
        )

    def stop(self, path: Path) -> Path:
        if self.header is None:
            raise RuntimeError("replay recorder has not been started")
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            {"type": "header", **self.header.__dict__},
            *({"type": "frame", **frame} for frame in self.frames),
        ]
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(
            "\n".join(json.dumps(line, sort_keys=True) for line in lines) + "\n", encoding="utf-8"
        )
        tmp.replace(path)
        return path


class ReplaySource:
    """Serves recorded Intents as an InputSource — drop-in replacement for keyboard.

    TODO(build): implement ``InputSource.poll``; verify divergence = 0 frames in tests.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        self.header = ReplayHeader(**{key: lines[0][key] for key in ReplayHeader.__annotations__})
        self.frames = lines[1:]
        self.index = 0

    def poll(self, dt: float, world):
        if self.index >= len(self.frames):
            return Intent()
        data = self.frames[self.index]["intent"]
        self.index += 1
        return Intent(
            tuple(data["move"]),
            tuple(data["aim"]),
            bool(data["attack_pressed"]),
            bool(data["dodge_pressed"]),
        )

    def reset(self) -> None:
        self.index = 0
