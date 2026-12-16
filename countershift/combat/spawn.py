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
    player_start: tuple[float, float] = (0.5, 0.80)  # fractions of arena w/h
    boss_start: tuple[float, float] = (0.5, 0.30)
    jitter_px: float = 0.0  # 0 for evaluation; small jitter for human play


class FightFactory:
    """Builds a fully wired fight (arena, player, boss, projectile pool, bus).

    TODO(build):
        * ``build(cfg, rng, controller_kind, policy_kind) -> Fight``
        * deterministic given (cfg, rng, controller_kind, policy_kind)
        * returns the concrete ``countershift.play.fight.Fight``
    """

    def __init__(self, spawn: SpawnConfig | None = None) -> None:
        self.spawn = spawn or SpawnConfig()

    def build(self, cfg, rng: Rng, player_controller: str, policy: str):
        # Combat owns construction inputs but must not create a static dependency on
        # the higher-level play/policy layers. Dynamic composition keeps the package
        # graph one-way while retaining this convenient public factory API.
        import importlib

        event_bus_cls = importlib.import_module("countershift.core.events").EventBus
        bot_factory_cls = importlib.import_module("countershift.play.bots").BotFactory
        fight_cls = importlib.import_module("countershift.play.fight").Fight
        observation_cls = importlib.import_module("countershift.play.observation").Observation
        ai_controller_cls = importlib.import_module("countershift.play.ai_controller").AIController
        guard_module = importlib.import_module("countershift.policy.guard")
        guard_config_cls, policy_factory_cls, policy_guard_cls = (
            guard_module.GuardConfig,
            guard_module.PolicyFactory,
            guard_module.PolicyGuard,
        )

        cfg = cfg.with_overrides(
            {
                "arena.spawn.player": list(self.spawn.player_start),
                "arena.spawn.boss": list(self.spawn.boss_start),
                "arena.spawn.jitter_px": self.spawn.jitter_px,
            }
        )
        player = None
        if player_controller not in (None, "human"):
            player = bot_factory_cls.build(player_controller, rng.fork("player"), cfg)
        fight = fight_cls(
            cfg,
            bus=event_bus_cls(),
            player_controller=player,
            player_kind=player_controller or "human",
            policy=policy,
            seed=rng.seed if hasattr(rng, "seed") else 0,
        )
        observation = observation_cls(cfg, bus=fight.bus)
        observation.attach(fight)
        controller = ai_controller_cls(
            fight,
            policy_factory_cls.build(policy, cfg),
            policy_guard_cls(guard_config_cls.from_config(cfg)),
            observation,
            cfg,
        )
        fight.attach_ai(controller)
        return fight
