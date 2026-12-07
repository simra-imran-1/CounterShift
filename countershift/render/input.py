"""Keyboard + mouse -> Intent. Lives here because it is the ONLY thing that needs pygame.

WHY NOT IN entities/: the architecture rule (docs/06) is that pygame is imported only by
the render layer, so the simulation stays headless-testable. A test enforces it.
"""

from __future__ import annotations

from typing import Any

from countershift.core.types import Vec2
from countershift.entities.intent import Intent


class KeyboardSource:
    """WASD + mouse aim + LMB attack + Space dodge.

    Needs pygame, so it lives behind an explicit import and never runs headless.
    ``view_scale``/``view_offset`` map window pixels to arena coordinates through the
    letterbox, so aiming works at any window size.
    """

    def __init__(self, bindings: dict[str, str] | None = None) -> None:
        try:
            import pygame  # noqa: PLC0415  (deliberate: keep the sim pygame-free)
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("KeyboardSource needs pygame installed") from exc
        self._pg = pygame
        # letters are K_w (lower case), named keys are K_SPACE (upper case) — pygame's
        # own constants, with the K_ prefix stripped
        self.bindings = bindings or {
            "up": "w", "down": "s", "left": "a", "right": "d", "dodge": "SPACE",
        }
        self._prev_attack = False
        self._prev_dodge = False

    def poll(self, dt: float, snap: Any) -> Intent:
        pg = self._pg
        keys = pg.key.get_pressed()
        b = self.bindings
        x = (1.0 if keys[getattr(pg, f"K_{b['right']}")] else 0.0) - \
            (1.0 if keys[getattr(pg, f"K_{b['left']}")] else 0.0)
        y = (1.0 if keys[getattr(pg, f"K_{b['down']}")] else 0.0) - \
            (1.0 if keys[getattr(pg, f"K_{b['up']}")] else 0.0)
        move = (x, y)
        mag = (x * x + y * y) ** 0.5
        if mag > 1.0:                      # normalise diagonals so they aren't faster
            move = (x / mag, y / mag)

        attack_now = pg.mouse.get_pressed(num_buttons=3)[0]
        dodge_now = keys[getattr(pg, f"K_{b['dodge']}")]
        intent = Intent(
            move=move,
            aim=getattr(self, "aim", (1.0, 0.0)),
            attack_pressed=attack_now and not self._prev_attack,
            dodge_pressed=dodge_now and not self._prev_dodge,
        )
        self._prev_attack, self._prev_dodge = attack_now, dodge_now
        return intent

    def set_aim(self, aim: Vec2) -> None:
        """Called by the app after mapping the mouse through the letterbox."""
        self.aim = aim
