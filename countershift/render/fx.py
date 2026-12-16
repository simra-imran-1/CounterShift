"""Juice: the difference between "shapes moving" and "combat".

WHY THIS EXISTS
    The proposal says "drawn with simple shapes", which is a constraint on *art assets*,
    not on feedback. All of the feel below is achievable with primitives.

FX INVENTORY
    1. HITSTOP       ~45 ms world freeze on a confirmed hit. Biggest feel win per line.
    2. SCREEN SHAKE  decaying offset per event, capped at 6 px (uncapped shake reads as
                     a bug), disable-able.
    3. TELEGRAPH     the arena-floor shape that grows over a wind-up. The most important
                     FX in the game: it IS the contract with the player.
    4. DODGE TRAIL   after-images decaying over ~180 ms.
    5. IMPACT BURST  short radial segments, 120 ms.
    6. VULNERABLE    pulsing outline while the boss is in a punish window.
    7. FLOATERS      small damage numbers rising and fading.

RULES
    * FX never affect simulation state. Ever.
    * Everything is a short-lived tuple-ish record; one update pass, one draw pass.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import pygame

from countershift.core.types import Vec2
from countershift.render.theme import PALETTE


@dataclass
class Effect:
    kind: str
    t0: float
    ttl: float
    pos: Vec2 = (0.0, 0.0)
    pos2: Vec2 = (0.0, 0.0)
    angle: float = 0.0
    radius: float = 0.0
    color: tuple[int, int, int] = (255, 255, 255)
    text: str = ""
    params: dict = field(default_factory=dict)

    @property
    def age(self) -> float:
        return 0.0

    def progress(self, now: float) -> float:
        if self.ttl <= 0:
            return 1.0
        return min(1.0, max(0.0, (now - self.t0) / self.ttl))

    def expired(self, now: float) -> bool:
        return now - self.t0 >= self.ttl


class FxManager:
    """Bounded list of short-lived visual effects."""

    def __init__(
        self,
        cap: int = 512,
        *,
        enabled: bool = True,
        shake_enabled: bool = True,
        hitstop_enabled: bool = True,
    ) -> None:
        self.cap = cap
        self.enabled = enabled
        self.shake_enabled = shake_enabled
        self.hitstop_enabled = hitstop_enabled
        self.effects: list[Effect] = []
        self._hitstop_until = -1.0
        self._shake_amp = 0.0
        self._shake_until = 0.0
        self._rng = random.Random(1234)  # visual-only jitter; never simulation

    # --- spawning -----------------------------------------------------------
    def spawn(self, kind: str, t: float, **kw) -> Effect | None:
        if not self.enabled:
            return None
        if len(self.effects) >= self.cap:
            self.effects.pop(0)  # drop oldest rather than unbounded growth
        effect = Effect(kind=kind, t0=t, ttl=kw.pop("ttl", 0.2), **kw)
        self.effects.append(effect)
        return effect

    def hitstop(self, t: float, duration: float = 0.045) -> None:
        if self.hitstop_enabled:
            self._hitstop_until = max(self._hitstop_until, t + duration)

    def shake(self, t: float, duration: float, amplitude: float) -> None:
        if not self.shake_enabled:
            return
        self._shake_amp = max(self._shake_amp, amplitude)
        self._shake_until = max(self._shake_until, t + duration)

    def burst(self, t: float, pos: Vec2, color=PALETTE.telegraph, count: int = 8) -> None:
        self.spawn("burst", t, ttl=0.12, pos=pos, color=color, params={"count": count})

    def floater(self, t: float, pos: Vec2, text: str, color=PALETTE.text) -> None:
        self.spawn("floater", t, ttl=0.65, pos=pos, text=text, color=color)

    def trail(self, t: float, pos: Vec2, color=PALETTE.player_dash) -> None:
        self.spawn("trail", t, ttl=0.18, pos=pos, color=color)

    # --- per-frame state ----------------------------------------------------
    def update(self, now: float) -> None:
        self.effects = [e for e in self.effects if not e.expired(now)]
        if now > self._shake_until:
            self._shake_amp = 0.0

    def hitstop_active(self, now: float) -> bool:
        return now < self._hitstop_until

    def advance_real_time(self, dt: float) -> None:
        """Advance time-based FX while simulation time is intentionally frozen."""
        self._hitstop_until -= max(0.0, dt)
        self._shake_until -= max(0.0, dt)

    def shake_offset(self, now: float) -> Vec2:
        if self._shake_amp <= 0.0 or now > self._shake_until:
            return (0.0, 0.0)
        remaining = max(0.0, (self._shake_until - now)) / 0.3
        amp = min(6.0, self._shake_amp) * min(1.0, remaining)
        return (self._rng.uniform(-amp, amp), self._rng.uniform(-amp, amp))

    def clear(self) -> None:
        self.effects.clear()
        self._shake_amp = 0.0

    # --- drawing ------------------------------------------------------------
    def draw(self, surface: pygame.Surface, now: float) -> None:
        for e in self.effects:
            p = e.progress(now)
            if e.kind == "burst":
                self._draw_burst(surface, e, p)
            elif e.kind == "trail":
                self._draw_trail(surface, e, p)
            elif e.kind == "floater":
                self._draw_floater(surface, e, p)

    @staticmethod
    def _draw_burst(surface: pygame.Surface, e: Effect, p: float) -> None:
        count = int(e.params.get("count", 8))
        length = 6 + 20 * p
        alpha = int(255 * (1.0 - p))
        if alpha <= 3:
            return
        for i in range(count):
            angle = (math.tau / count) * i
            x0 = e.pos[0] + math.cos(angle) * (4 + length * 0.4)
            y0 = e.pos[1] + math.sin(angle) * (4 + length * 0.4)
            x1 = e.pos[0] + math.cos(angle) * (6 + length)
            y1 = e.pos[1] + math.sin(angle) * (6 + length)
            pygame.draw.line(surface, e.color, (x0, y0), (x1, y1), 2)

    @staticmethod
    def _draw_trail(surface: pygame.Surface, e: Effect, p: float) -> None:
        radius = 13 * (1.0 - 0.45 * p)
        alpha = 110 * (1.0 - p)
        if alpha <= 4:
            return
        ghost = pygame.Surface((int(radius * 2 + 4), int(radius * 2 + 4)), pygame.SRCALPHA)
        pygame.draw.circle(
            ghost,
            (*e.color, int(alpha)),
            (ghost.get_width() // 2, ghost.get_height() // 2),
            int(radius),
        )
        surface.blit(ghost, (e.pos[0] - ghost.get_width() / 2, e.pos[1] - ghost.get_height() / 2))

    @staticmethod
    def _draw_floater(surface: pygame.Surface, e: Effect, p: float) -> None:
        if not e.text:
            return
        font = pygame.font.Font(None, 18)
        surf = font.render(e.text, True, e.color)
        surf.set_alpha(int(255 * (1.0 - p)))
        surface.blit(surf, (e.pos[0] - surf.get_width() / 2, e.pos[1] - 24 - 22 * p))
