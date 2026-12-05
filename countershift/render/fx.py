"""Juice: the difference between "shapes moving" and "combat".

WHY THIS EXISTS
    The proposal says "drawn with simple shapes", which is a constraint on *art
    assets*, not on feedback. All of the feel below is achievable with primitives and a
    few hundred lines, and it is what makes an adaptive boss legible.

FX INVENTORY (each is small and independently toggleable for perf)
    1. HITSTOP        45 ms world freeze on a confirmed hit. The single biggest feel win.
                      Implemented as a dt multiplier in Fight.step, not a real sleep.
    2. SCREEN SHAKE   tiny decaying offset per event; amplitude per event type.
                      Must be capped (<=6 px) or it reads as a bug, and must be
                      disable-able in options (accessibility + projector demo).
    3. TELEGRAPH      the most important FX in the game. Boss commits to an attack ->
                      arena-floor shape (arc / ring / lane) grows over the wind-up with
                      an easing curve, plus a rising audio tone. Fully visible at least
                      300 ms before damage. This is the contract with the player.
    4. DODGE TRAIL    after-image ghosts decaying over ~180 ms. Communicates i-frames
                      spatially and rewards the player visually for a correct read.
    5. IMPACT BURST   N short line segments radiating from the hit point, 120 ms.
                      Cheap, and it makes contact feel physical.
    6. DAMAGE NUMBERS optional, small, floating up, dimmed. Off by default in eval,
                      on for human play (they are a form of feedback/learning for the
                      player, but they clutter the AI panel).
    7. SHIELD STATE   boss silhouette gets a hard-edged shield arc + a brightness lift
                      on contact; blocked hits spawn a white spark fan (not a red one).
                      The player must be able to tell "that didn't work" instantly.
    8. VULNERABLE     a pulsing outline + a soft ground glow while the boss is in a
                      punish window. This is how the player learns to exploit openings —
                      and it is what makes the counter-strategy *readable*.
    9. MODE SWITCH    a discrete, 0.35 s pulse: floor vignette flashes in the new mode's
                      colour + the HUD chip animates. Slightly theatrical on purpose so
                      the adaptation is visible in a demo recording.
   10. LOW-HP VIGNETTE red pulse at <25% HP, boss and player alike.

IMPLEMENTATION NOTES
    * All FX are a flat list of short-lived objects with (t0, ttl, kind, params).
      One pass to update, one to draw. No particles framework.
    * FX never affect simulation state. If you ever need FX to change gameplay, that is
      a design smell — put it in the mode, not the renderer.
    * Draw order: floor -> telegraphs -> projectiles -> entities -> effects -> HUD.

STATUS: STUB — inventory agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from countershift.core.types import Vec2


@dataclass
class Effect:
    kind: str
    t0: float
    ttl: float
    pos: Vec2 = (0.0, 0.0)
    angle: float = 0.0
    radius: float = 0.0
    color: tuple[int, int, int] = (255, 255, 255)
    params: dict = field(default_factory=dict)


class FxManager:
    """Bounded list of short-lived visual effects.

    TODO(build):
        * ``spawn(kind, **kw)`` with hard cap (drop oldest / ignore when saturated)
        * ``update(now)`` -> cull expired
        * one draw method per kind; keep them tiny and data-driven
        * ``hitstop_active(now) -> bool`` consulted by Fight.step
        * ``shake_offset(now) -> Vec2`` consumed by the renderer's camera
    """

    def __init__(self, cap: int = 512) -> None:
        self.cap = cap
        self.effects: list[Effect] = []

    def spawn(self, kind: str, **kw) -> Effect:  # noqa: ANN003
        raise NotImplementedError

    def update(self, now: float) -> None:
        raise NotImplementedError

    def clear(self) -> None:
        raise NotImplementedError

    def hitstop_active(self, now: float) -> bool:
        raise NotImplementedError

    def shake_offset(self, now: float) -> Vec2:
        raise NotImplementedError
