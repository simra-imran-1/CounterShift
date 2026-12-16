"""Headless, seeded corpus generation using the real fight and policy loop."""

from __future__ import annotations

from pathlib import Path

from countershift.core.config import Config
from countershift.core.events import EventBus
from countershift.core.rng import Rng
from countershift.modeling.dataset import ARCHETYPE_TO_STYLE
from countershift.play.ai_controller import AIController
from countershift.play.bots import BotFactory
from countershift.play.fight import Fight
from countershift.play.observation import Observation
from countershift.policy.guard import GuardConfig, PolicyFactory, PolicyGuard
from countershift.telemetry.behavior_tracker import BehaviorTracker
from countershift.telemetry.features import FeatureParams
from countershift.telemetry.logger import FightLogger


class SimulatedCorpusRunner:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def run_fight(self, spec, i):
        seed = spec.seed + i
        archetype = spec.archetypes[i % len(spec.archetypes)]
        kind = {
            "berserker": "rusher",
            "turtle": "camper",
            "opportunist": "kiter",
            "balanced": "blended",
        }.get(archetype, archetype)
        rng = Rng(seed, "corpus")
        overrides = {}
        if spec.jitter:
            factor = lambda lo, hi: rng.uniform(lo, hi)  # noqa: E731
            overrides.update(
                {
                    "bots.reaction_delay": factor(0.85, 1.15)
                    * float(self.cfg.get("bots.reaction_delay", 0.22)),
                    "bots.aim_noise": factor(0.85, 1.15)
                    * float(self.cfg.get("bots.aim_noise", 0.08)),
                    "bots.rusher.aggression": factor(0.9, 1.05)
                    * float(self.cfg.get("bots.rusher.aggression", 0.95)),
                    "bots.rusher.dodge_discipline": min(
                        1.0,
                        factor(0.8, 1.2)
                        * float(self.cfg.get("bots.rusher.dodge_discipline", 0.25)),
                    ),
                    "bots.kiter.greed": min(
                        1.0, factor(0.8, 1.2) * float(self.cfg.get("bots.kiter.greed", 0.2))
                    ),
                    "bots.kiter.dodge_discipline": min(
                        1.0,
                        factor(0.8, 1.2) * float(self.cfg.get("bots.kiter.dodge_discipline", 0.7)),
                    ),
                    "bots.camper.dodge_discipline": min(
                        1.0,
                        factor(0.8, 1.2) * float(self.cfg.get("bots.camper.dodge_discipline", 0.9)),
                    ),
                    "bots.random.attack_prob": min(
                        1.0, factor(0.8, 1.2) * float(self.cfg.get("bots.random.attack_prob", 0.15))
                    ),
                }
            )
        if archetype == "balanced":
            overrides["bots.blend_alpha"] = rng.uniform(0.0, min(0.5, spec.blend_max))
        cfg = self.cfg.with_overrides(overrides).with_difficulty(
            getattr(spec, "difficulty", None) or self.cfg.get("difficulty.default", "medium")
        )
        boss_policy = spec.boss_policies[i % len(spec.boss_policies)]
        boss_policy = {"adaptive_rule": "rule_based", "adaptive_bandit": "bandit_ucb"}.get(
            boss_policy, boss_policy
        )
        bus = EventBus()
        bot = BotFactory.build(kind, rng.fork("bot"), cfg)
        fight = Fight(
            cfg,
            bus=bus,
            player_controller=bot,
            player_kind=kind,
            policy=boss_policy,
            seed=seed,
            fight_id=f"fight_{i:04d}",
            max_seconds=spec.fight_seconds,
        )
        policy = PolicyFactory.build(boss_policy, cfg, seed=seed)
        observation = Observation(
            cfg, bus=bus, style_true=ARCHETYPE_TO_STYLE.get(archetype, "unknown")
        )
        observation.attach(fight)
        controller = AIController(
            fight, policy, PolicyGuard(GuardConfig.from_config(cfg)), observation, cfg
        )
        fight.attach_ai(controller)
        tracker = BehaviorTracker(
            bus,
            float(cfg.get("telemetry.sample_hz", 20)),
            float(cfg.get("telemetry.window_seconds", 6)),
            FeatureParams.from_config(cfg),
        )
        logger = None
        if getattr(spec, "log", False):
            logger = FightLogger(
                Path("data/fights"),
                fight.fight_id,
                {
                    "fight_id": fight.fight_id,
                    "seed": seed,
                    "player_kind": kind,
                    "policy": boss_policy,
                    "style_true": ARCHETYPE_TO_STYLE.get(archetype, "unknown"),
                    "archetype": archetype,
                    "alpha": overrides.get("bots.blend_alpha", 0.0),
                    "config_hash": cfg.cfg_hash(),
                },
            )
            bus.subscribe(None, logger.log_event)

        def sample(snap, dt):
            observation.on_tick(snap, dt)
            tracker.tick(snap, dt)

        fight.on_telemetry_tick = sample
        rows = []
        next_classify = float(spec.warmup_exclude_seconds)
        while fight.step():
            if fight.clock.now >= next_classify:
                fv = tracker.features(fight.clock.now)
                if fv is not None:
                    label = ARCHETYPE_TO_STYLE.get(archetype, "unknown")
                    row = fv.to_row()
                    row.update(
                        {
                            "fight_id": fight.fight_id,
                            "seed": seed,
                            "bot_kind": kind,
                            "archetype": archetype,
                            "style_label": label,
                            "label_ambiguous": archetype == "balanced",
                            "alpha": overrides.get("bots.blend_alpha", 0.0),
                            "boss_policy": boss_policy,
                            "t_window": fv.window_end,
                        }
                    )
                    rows.append(row)
                    if logger:
                        logger.log_features(fv, fight.boss.mode.value, label)
                    next_classify += spec.classify_interval
        result = fight.result()
        if logger:
            logger.close({"outcome": result.outcome.value, "duration": result.duration})
        return rows


def generate_corpus(cfg, spec):
    from countershift.modeling.dataset import CorpusBuilder

    return CorpusBuilder().build(spec, SimulatedCorpusRunner(cfg))
