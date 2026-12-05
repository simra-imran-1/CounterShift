"""Fight setup: arena, spawn positions, entitiy construction from config.

WHY THIS EXISTS
    Every experiment must start from an identical, seeded starting state. Scattering
    spawn logic across the scene code is how you accidentally give the adaptive boss an
    easier initial spawn than the static one. One function builds a fight, period.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass

from countershift.core.rng import Rng


@dataclass
class SpawnConfig:
    player_start: tuple[float, float] = (0.5, 0.80)   # fractions of arena w/h
    boss_start: tuple[float, float] = (0.5, 0.30)
    jitter_px: float = 0.0        # 0 for evaluation; small jitter for human play


class FightFactory:
    """Builds a fully wired fight (arena, player, boss, projectile pool, bus).

    TODO(build):
        * ``build(cfg, rng, controller_kind, policy_kind) -> Fight``
        * deterministic given (cfg, rng, controller_kind, policy_kind)
        * returns the concrete ``countershift.play.fight.Fight``
    """

    def __init__(self, spawn: SpawnConfig | None = None) -> None:
        self.spawn = spawn or SpawnConfig()

    def build(self, cfg, rng: Rng, player_controller: str, policy: str):  # noqa: ANN001
        raise NotImplementedError("FightFactory.build")
