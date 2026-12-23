from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from countershift.core.types import Vec2


@dataclass(slots=True)
class Intent:
    """One frame of wishes. Buttons are edge-triggered by the source, not here."""

    move: Vec2 = (0.0, 0.0)  # desired direction, magnitude 0..1
    aim: Vec2 = (1.0, 0.0)  # desired facing / attack direction
    attack_pressed: bool = False
    dodge_pressed: bool = False


class InputSource(Protocol):
    """Anything that can produce an Intent for the current frame."""

    def poll(self, dt: float, snap: Any) -> Intent: ...
