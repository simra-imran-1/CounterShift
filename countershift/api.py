"""scikit-learn style API for the simulation — for experiments and notebooks.

WHY THIS EXISTS
    The team will spend a lot of time in notebooks ("does this feature separate styles?",
    "what if slam_windup is 0.7?"). Making the sim look like an sklearn estimator means
    a notebook never needs to know about clocks, windows, or event buses:

        from countershift.api import Sim
        sim = Sim.from_config("configs/base.yaml")
        df = sim.run(policy="q_learning", player="rusher", seconds=60, seed=3)

DESIGN
    * ``Sim`` is a thin facade over Session/Fight — no new logic, no state of its own.
    * Every method is deterministic given ``seed``.
    * Returns tidy DataFrames, never nested dicts, because that is what pandas and the
      plotting code already expect.

STATUS: STUB — facade agreed, bodies pending.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


class Sim:
    """Facade: run fights and get DataFrames back."""

    def __init__(self, config: str | Path = "configs/base.yaml", seed: int = 0) -> None:
        self.config = config
        self.seed = seed

    @classmethod
    def from_config(cls, path: str | Path, seed: int = 0) -> Sim:
        return cls(path, seed)

    def run(
        self,
        policy: str = "rule_based",
        player: str = "rusher",
        seconds: float = 60.0,
        seed: int | None = None,
        difficulty: str | None = None,
    ) -> pd.DataFrame:
        """Run one fight headless; return the per-window sample DataFrame."""
        from countershift.core.config import Config
        from countershift.core.events import EventBus
        from countershift.core.rng import Rng
        from countershift.play.bots import BotFactory
        from countershift.play.fight import Fight
        from countershift.play.observation import Observation
        from countershift.policy.guard import GuardConfig, PolicyFactory, PolicyGuard
        from countershift.telemetry.behavior_tracker import BehaviorTracker
        from countershift.telemetry.features import FeatureParams

        config_path = Path(self.config)
        if not config_path.exists() and config_path.suffix == "":
            config_path = Path("configs") / f"{config_path.name}.yaml"
        cfg = Config.load(config_path).with_difficulty(difficulty)
        actual_seed = self.seed if seed is None else seed
        player_name = player
        bus = EventBus()
        player_controller = BotFactory.build(player_name, Rng(actual_seed, "api"), cfg)
        fight = Fight(
            cfg,
            bus=bus,
            player_controller=player_controller,
            player_kind=player_name,
            policy=policy,
            seed=actual_seed,
            max_seconds=seconds,
        )
        observation = Observation(cfg, bus=bus)
        observation.attach(fight)
        controller = __import__(
            "countershift.play.ai_controller", fromlist=["AIController"]
        ).AIController(
            fight,
            PolicyFactory.build(policy, cfg),
            PolicyGuard(GuardConfig.from_config(cfg)),
            observation,
            cfg,
        )
        fight.attach_ai(controller)
        tracker = BehaviorTracker(
            bus,
            float(cfg.get("telemetry.sample_hz", 20)),
            float(cfg.get("telemetry.window_seconds", 6)),
            FeatureParams.from_config(cfg),
        )
        rows = []

        def sample(snap, dt):
            observation.on_tick(snap, dt)
            tracker.tick(snap, dt)
            fv = tracker.features(snap.t)
            if fv is not None:
                rows.append(
                    fv.to_row()
                    | {"boss_mode": snap.boss.mode.value, "style_pred": observation.style.value}
                )

        fight.on_telemetry_tick = sample
        while fight.step():
            pass
        return pd.DataFrame(rows)

    def sweep(
        self,
        policies: list[str] | None = None,
        players: list[str] | None = None,
        seeds: int = 10,
        difficulty: str | None = None,
    ) -> pd.DataFrame:
        """Run a small matrix; return the per-fight index DataFrame."""
        from countershift.core.config import Config
        from countershift.evaluation.harness import SweepRunner, SweepSpec

        config_path = Path(self.config)
        if not config_path.exists() and config_path.suffix == "":
            config_path = Path("configs") / f"{config_path.name}.yaml"
        cfg = Config.load(config_path)
        return SweepRunner(
            SweepSpec(
                policies=policies or list(cfg.get("evaluation.policies", [])),
                bots=players or list(cfg.get("evaluation.bots", [])),
                seeds=list(range(seeds)),
                config_path=str(config_path),
                max_fight_seconds=float(cfg.get("evaluation.max_fight_seconds", 90)),
                save_logs=bool(cfg.get("evaluation.save_logs", False)),
                out_dir=str(cfg.get("evaluation.out_dir", "data/sweeps")),
                difficulty=difficulty or cfg.get("difficulty.default", "medium"),
            )
        ).run()

    def features(
        self, policy: str = "rule_based", player: str = "rusher", seconds: float = 60.0
    ) -> pd.DataFrame:
        """Just the feature stream — handy for notebook exploration."""
        return self.run(policy, player, seconds)
