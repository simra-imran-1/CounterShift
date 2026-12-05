"""Input intents — the contract between "whoever is driving" and the player entity.

WHY THIS EXISTS
    The player is driven by three very different things: a keyboard, a scripted bot,
    and (later) a recorded action trace. If the player entity read pygame directly we
    could never run headless. So everything upstream of the player produces an
    ``Intent`` and the player entity only knows about intents.

    human  -> KeyboardSource  --.
    bot    -> BotController   ---+--> Intent --> Player.apply(intent, dt) --> World
    replay -> TraceSource     --'

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from countershift.core.types import Vec2


@dataclass(slots=True)
class Intent:
    """One frame of wishes. Buttons are edge-triggered by the source, not here."""

    move: Vec2 = (0.0, 0.0)          # desired direction, magnitude 0..1
    aim: Vec2 = (1.0, 0.0)           # desired facing / attack direction
    attack_pressed: bool = False
    dodge_pressed: bool = False


class InputSource(Protocol):
    """Anything that can produce an Intent for the current frame."""

    def poll(self, dt: float, world: "WorldSnapshot") -> Intent:  # noqa: F821
        ...


@dataclass
class KeyboardSource:
    """WASD + mouse aim + LMB attack + Space dodge (all remappable in config).

    TODO(build): read pygame key state, normalise diagonal movement, edge-trigger
    attack/dodge, map mouse position to arena coords (accounting for letterboxing).
    """

    def poll(self, dt: float, world: "WorldSnapshot") -> Intent:  # noqa: F821
        raise NotImplementedError("KeyboardSource.poll")
