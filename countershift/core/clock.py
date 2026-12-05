"""Time source. The ONLY place that asks the wall clock.

WHY THIS EXISTS
    Headless evaluation must run fast and reproducibly. If gameplay code calls
    ``pygame.time.Clock`` or ``time.time`` directly, headless mode either breaks or
    becomes untestable. So the whole game reads time from a Clock object:

        RealTimeClock : wraps pygame clock, fixed dt, for the playable build
        FixedStepClock: advances a virtual clock by exactly dt per tick, no sleeping
        AcceleratedClock: fixed step x speed multiplier, for "watch AI learn" replays

    Rule: nothing outside this module imports ``time`` or ``pygame.time``.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass


class Clock:
    """Abstract tick source."""

    def tick(self) -> float:
        """Advance one game tick and return dt in seconds."""
        raise NotImplementedError

    @property
    def now(self) -> float:
        """Seconds since the fight started (simulation time, not wall time)."""
        raise NotImplementedError

    @property
    def frame(self) -> int:
        raise NotImplementedError


@dataclass
class FixedStepClock(Clock):
    """Deterministic virtual clock: every tick is exactly ``dt``."""

    dt: float = 1.0 / 60.0
    _now: float = 0.0
    _frame: int = 0

    def tick(self) -> float:
        raise NotImplementedError("FixedStepClock.tick")

    @property
    def now(self) -> float:
        raise NotImplementedError

    @property
    def frame(self) -> int:
        raise NotImplementedError


class RealTimeClock(Clock):
    """Pygame-backed clock for the playable build.

    TODO(build):
        * cap dt at ~0.05 s so an alt-tab pause never tunnels the boss through walls,
        * optional ``--record`` mode stores the dt sequence so a run can be replayed
          deterministically by FixedStepClock.
    """

    def __init__(self, target_fps: int = 60) -> None:
        raise NotImplementedError("RealTimeClock.__init__")


class AcceleratedClock(FixedStepClock):
    """Fixed step with a speed multiplier + optional hard frame cap.

    TODO(build): used by ``countershift.play.replay`` to fast-forward a recorded fight.
    """
