"""Event bus + the canonical event type list.

WHY THIS EXISTS
    Telemetry, the HUD, audio, and the learning layer all need to know that *something*
    happened, without combat code importing any of them. Combat emits events; everyone
    else subscribes. This is also the natural place to define the schema that ends up
    in the fight CSV, so the data contract lives in one file.

DESIGN
    * Events are frozen dataclasses with ``t`` (sim seconds) and ``kind``.
    * The ``EventKind`` enum is the single source of truth for log columns.
    * ``EventBus`` is synchronous and allocation-light (a dict of lists of callables).
    * Events are also drained into a ring buffer per fight -> replay + analysis.

IMPLEMENTATION NOTES
    * Keep the hot path cheap: ``bus.emit(ev)`` must be an inline-friendly loop, no
      isinstance chains. Consider pre-grouped dispatch by ``kind``.
    * Headless eval can pass a no-op bus to skip allocation entirely.

STATUS: STUB — schema agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from countershift.core.types import BossMode, PlayerStyle


class EventKind(str, Enum):
    # fight lifecycle
    FIGHT_START = "fight_start"
    FIGHT_END = "fight_end"
    # combat
    PLAYER_ATTACK = "player_attack"
    PLAYER_ATTACK_HIT = "player_attack_hit"
    PLAYER_DODGE = "player_dodge"
    PLAYER_DAMAGED = "player_damaged"
    PLAYER_DEATH = "player_death"
    BOSS_ATTACK = "boss_attack"
    BOSS_ATTACK_HIT = "boss_attack_hit"
    BOSS_DAMAGED = "boss_damaged"
    BOSS_DEATH = "boss_death"
    PROJECTILE_SPAWN = "projectile_spawn"
    PROJECTILE_HIT = "projectile_hit"
    SHIELD_BLOCK = "shield_block"
    # AI telemetry
    STYLE_UPDATE = "style_update"
    MODE_SWITCH = "mode_switch"
    POLICY_UPDATE = "policy_update"
    EXPLORATION = "exploration"


@dataclass(frozen=True, slots=True)
class Event:
    """Base event. Subclasses add payload; consumers switch on ``kind``."""

    kind: EventKind
    t: float
    data: dict[str, Any] = field(default_factory=dict)


# Convenience constructors keep call sites readable:
#   emit(ev_player_hit(t, dmg=12, crit=False))
def ev_style_update(t: float, style: PlayerStyle, confidence: float,
                    features: dict[str, float]) -> Event:
    raise NotImplementedError("ev_style_update")


def ev_mode_switch(t: float, frm: BossMode, to: BossMode, reason: str) -> Event:
    raise NotImplementedError("ev_mode_switch")


def ev_damage(t: float, target: str, amount: float, source: str) -> Event:
    raise NotImplementedError("ev_damage")


Handler = Callable[[Event], None]


class EventBus:
    """Minimal synchronous pub/sub.

    TODO(build):
        * ``subscribe(kind | None, handler)`` (None = all kinds)
        * ``emit(event)`` -> call handlers, then append to ``self.log`` ring buffer
        * ``drain()`` -> list[Event] and clear (used by the CSV writer per fight)
    """

    def __init__(self, max_log: int = 200_000) -> None:
        self.max_log = max_log

    def subscribe(self, kind: EventKind | None, handler: Handler) -> None:
        raise NotImplementedError

    def emit(self, event: Event) -> None:
        raise NotImplementedError

    def drain(self) -> list[Event]:
        raise NotImplementedError

    def reset(self) -> None:
        raise NotImplementedError
