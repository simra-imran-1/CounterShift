"""The fight orchestrator: ONE tick = the whole game, in a fixed, documented order.

WHY THIS EXISTS
    This is the spine of the project. It owns the per-tick pipeline that every other
    module plugs into, and it is identical for the playable build, headless eval, and
    replay. If the order here is right, every subsystem stays decoupled; if it is wrong,
    you get one-frame hit-detection bugs that take days to find.

THE TICK PIPELINE (order is normative — do not reorder without a test)
    1. advance clock               dt from the Clock (fixed or real)
    2. poll input                  human keyboard / bot / replay -> Intent
    3. player.update(intent, dt)   movement, cooldowns, attack state machine, dodge
    4. boss.update(world, dt)      active mode ticks (movement, telegraphs, projectiles)
    5. projectiles.update(dt)      integrate + wall despawn
    6. hit resolution              player->boss, boss->player, projectile->player,
                                   in that order, each through HitResolver
    7. outcome check               hp <= 0 / timeout -> Outcome, end fight
    8. snapshot world              build the immutable WorldSnapshot
    9. telemetry.tick(snapshot)    sample the sliding window at fixed rate
   10. AI control tick             at decision interval: features -> classify -> decide
                                   -> guard -> boss.set_mode
   11. events flush                bus.drain() -> logger / HUD widgets / audio cues
   12. render (if not headless)    *read-only* consumer of the WorldSnapshot

    Rule: steps 1-9 never read AI state. The AI (10) only influences the world through
    ``boss.set_mode``. That single chokepoint is what makes "static vs adaptive" a
    clean A/B: same code path, different policy object.

HEADLESS MODE
    Steps 11-12 become no-ops and the clock is FixedStepClock, so a 60 s fight runs in
    a few milliseconds. Nothing else changes — which is exactly why headless numbers
    mean something.

STATUS: STUB — pipeline specified, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass

from countershift.core.clock import Clock
from countershift.core.config import Config
from countershift.core.events import EventBus
from countershift.core.types import Outcome, WorldSnapshot


@dataclass
class FightResult:
    """Everything an evaluation row needs, no more."""

    fight_id: str
    seed: int
    player_kind: str            # "human" | bot name
    policy: str                 # policy name
    outcome: Outcome
    duration: float
    damage_dealt: float         # boss -> player (boss's score)
    damage_taken: float         # player -> boss
    style_counts: dict[str, int]      # how often each style was detected
    mode_counts: dict[str, int]       # how much time each mode was active
    switches: int
    exploration_decisions: int
    guard_blocks: int
    converge_time: float | None       # seconds until the policy stopped exploring


class Fight:
    """Holds the world for one fight and advances it.

    TODO(build):
        * ``step() -> bool`` -> False when the fight is over
        * ``run(max_seconds) -> FightResult`` -> headless fast path
        * ``snapshot() -> WorldSnapshot`` -> cheap value object for render/HUD
        * ``reset(seed)`` -> reuse the object across a sweep (avoid allocation churn)
        * expose ``telemetry``, ``policy``, ``guard`` for the HUD's debug panel
    """

    def __init__(self, cfg: Config, clock: Clock, bus: EventBus, *,
                 player_controller, policy, logger=None) -> None:  # noqa: ANN001
        self.cfg = cfg
        self.clock = clock
        self.bus = bus
        self.player_controller = player_controller
        self.policy = policy
        self.logger = logger

    def step(self) -> bool:
        raise NotImplementedError("Fight.step")

    def run(self, max_seconds: float = 120.0) -> FightResult:
        raise NotImplementedError("Fight.run")

    def snapshot(self) -> WorldSnapshot:
        raise NotImplementedError

    @property
    def is_over(self) -> bool:
        raise NotImplementedError

    @property
    def outcome(self) -> Outcome | None:
        raise NotImplementedError
