"""Pygame window, main loop, and the thin pygame boundary.

WHY THIS EXISTS
    Exactly one module imports pygame. Everything else is pure simulation. That rule is
    what lets headless evaluation run without a display and lets us unit-test gameplay
    on a CI box with no graphics. If you find yourself importing pygame elsewhere,
    you are about to break the split.

RESPONSIBILITIES
    * create/scale the window (fixed logical 960x600, letterbox to the real window),
    * map mouse -> arena coordinates through that letterbox,
    * own the main loop: fixed timestep accumulator -> Fight.step -> render,
    * handle pause (P), debug toggle (F1), restart (R), quit (Esc),
    * never contain game logic.

FIXED TIMESTEP
    Render at vsync (or 60), simulate at exactly 1/60 s with an accumulator, max 5
    catch-up steps per frame. This is what makes the game deterministic enough for
    replay and keeps the sim identical to headless.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from countershift.core.types import WorldSnapshot


class App:
    """Pygame application shell.

    TODO(build):
        * ``__init__(cfg, player_kind="human", policy="rule_based")``
        * ``run()`` -> main loop; returns FightResult
        * ``_render(snap)`` -> ArenaView + Hud + end screen
        * ``_handle_events()`` -> keyboard/mouse + window events
        * ``_pause_menu()`` -> policy switcher (nice for live demos: flip adaptive
          on/off mid-fight and *show* the difference) — cheap and very convincing
        * ``--record`` flag -> attach ReplayRecorder
    """

    def __init__(self, cfg=None, player_kind: str = "human",  # noqa: ANN001
                 policy: str = "rule_based") -> None:
        self.player_kind = player_kind
        self.policy = policy

    def run(self):  # noqa: ANN201
        raise NotImplementedError("App.run")

    def _render(self, snap: WorldSnapshot) -> None:
        raise NotImplementedError

    def _handle_events(self) -> bool:
        """Returns False to quit."""
        raise NotImplementedError
