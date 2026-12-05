"""Time source. The ONLY place that asks the wall clock.

WHY THIS EXISTS
    Headless evaluation must run fast and reproducibly. If gameplay code calls
    ``pygame.time.Clock`` or ``time.time`` directly, headless mode either breaks or
    becomes untestable. So the whole game reads time from a Clock object:

        RealTimeClock    : wall clock, capped dt, for the playable build
        FixedStepClock   : advances a virtual clock by exactly dt per tick, no sleeping
        AcceleratedClock : fixed step x speed multiplier, for "watch it learn" replays

    Rule: nothing outside this module (and render/app.py) imports ``time``.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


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

    @property
    def dt(self) -> float:
        raise NotImplementedError

    def reset(self) -> None:
        raise NotImplementedError


@dataclass
class FixedStepClock(Clock):
    """Deterministic virtual clock: every tick is exactly ``dt``."""

    fixed_dt: float = 1.0 / 60.0
    _now: float = field(default=0.0, init=False)
    _frame: int = field(default=0, init=False)

    def tick(self) -> float:
        self._now += self.fixed_dt
        self._frame += 1
        return self.fixed_dt

    @property
    def now(self) -> float:
        return self._now

    @property
    def frame(self) -> int:
        return self._frame

    @property
    def dt(self) -> float:
        return self.fixed_dt

    def reset(self) -> None:
        self._now = 0.0
        self._frame = 0


class RealTimeClock(Clock):
    """Wall-clock source for the playable build.

    dt is capped at ``max_dt`` so an alt-tab pause can never tunnel the boss through
    a wall or skip a whole telegraph. The simulation still runs on fixed steps — this
    clock only reports how much real time elapsed, and ``App`` feeds it into an
    accumulator.
    """

    def __init__(self, target_fps: int = 60, max_dt: float = 0.05) -> None:
        self.target_fps = target_fps
        self.max_dt = max_dt
        self._last = time.perf_counter()
        self._now = 0.0
        self._frame = 0

    def tick(self) -> float:
        current = time.perf_counter()
        dt = current - self._last
        self._last = current
        dt = min(dt, self.max_dt)
        self._now += dt
        self._frame += 1
        return dt

    @property
    def now(self) -> float:
        return self._now

    @property
    def frame(self) -> int:
        return self._frame

    @property
    def dt(self) -> float:
        return 1.0 / self.target_fps

    def reset(self) -> None:
        self._last = time.perf_counter()
        self._now = 0.0
        self._frame = 0


class AcceleratedClock(FixedStepClock):
    """Fixed step with a speed multiplier, for replaying a recorded fight.

    ``speed=0.5`` plays at half speed (useful to show a decision happening);
    the simulation itself always advances by exactly ``fixed_dt`` per tick.
    """

    def __init__(self, speed: float = 1.0, fixed_dt: float = 1.0 / 60.0) -> None:
        super().__init__(fixed_dt=fixed_dt)
        self.speed = max(0.01, speed)

    def ticks_per_second(self) -> float:
        return self.target_fps if hasattr(self, "target_fps") else 60.0 * self.speed
