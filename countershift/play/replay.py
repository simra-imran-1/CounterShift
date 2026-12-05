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

    def start(self, header: ReplayHeader) -> None:
        raise NotImplementedError

    def record(self, t: float, intent: Intent, mode: str) -> None:
        raise NotImplementedError

    def stop(self, path: Path) -> Path:
        raise NotImplementedError


class ReplaySource:
    """Serves recorded Intents as an InputSource — drop-in replacement for keyboard.

    TODO(build): implement ``InputSource.poll``; verify divergence = 0 frames in tests.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def poll(self, dt: float, world):  # noqa: ANN001, ANN201
        raise NotImplementedError("ReplaySource.poll")
