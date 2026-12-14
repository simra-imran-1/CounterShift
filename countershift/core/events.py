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
    * Events are also drained into a bounded log per fight -> replay + analysis.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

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
    """Base event. Consumers switch on ``kind``."""

    kind: EventKind
    t: float
    data: dict[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Convenience constructors — keep call sites readable
# --------------------------------------------------------------------------- #
def ev_style_update(
    t: float, style: PlayerStyle, confidence: float, features: dict[str, float] | None = None
) -> Event:
    return Event(
        EventKind.STYLE_UPDATE,
        t,
        {
            "style": style.value,
            "confidence": round(confidence, 4),
            "features": features or {},
        },
    )


def ev_mode_switch(t: float, frm: BossMode, to: BossMode, reason: str = "") -> Event:
    return Event(
        EventKind.MODE_SWITCH,
        t,
        {
            "from": frm.value,
            "to": to.value,
            "reason": reason,
        },
    )


def ev_damage(t: float, target: str, amount: float, source: str) -> Event:
    kind = EventKind.PLAYER_DAMAGED if target == "player" else EventKind.BOSS_DAMAGED
    return Event(kind, t, {"amount": amount, "source": source, "target": target})


def ev_action(t: float, kind: EventKind, **data: Any) -> Event:
    return Event(kind, t, data)


Handler = Callable[[Event], None]


class EventBus:
    """Minimal synchronous pub/sub with a bounded event log."""

    def __init__(self, max_log: int = 200_000) -> None:
        self.max_log = max_log
        self._handlers: dict[EventKind | None, list[Handler]] = defaultdict(list)
        self._log: list[Event] = []
        self._dropped = 0

    def subscribe(self, kind: EventKind | None, handler: Handler) -> None:
        """Subscribe to one kind, or ``None`` for all kinds."""
        self._handlers[kind].append(handler)

    def unsubscribe(self, kind: EventKind | None, handler: Handler) -> None:
        handlers = self._handlers.get(kind, [])
        if handler in handlers:
            handlers.remove(handler)

    def emit(self, event: Event) -> None:
        for handler in self._handlers.get(event.kind, ()):  # type: ignore[arg-type]
            handler(event)
        for handler in self._handlers.get(None, ()):
            handler(event)
        if len(self._log) < self.max_log:
            self._log.append(event)
        else:
            self._dropped += 1

    def drain(self) -> list[Event]:
        """Return the accumulated log and clear it."""
        out = self._log
        self._log = []
        return out

    def peek(self, n: int = 5) -> list[Event]:
        """Last ``n`` events without consuming — for the HUD ticker."""
        return self._log[-n:]

    @property
    def dropped(self) -> int:
        return self._dropped

    def reset(self) -> None:
        """Clear the log. Handlers survive (they belong to the subsystems)."""
        self._log = []
        self._dropped = 0

    def __len__(self) -> int:
        return len(self._log)
