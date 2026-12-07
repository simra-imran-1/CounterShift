"""Headless deterministic corpus runner for Hamza's style model."""
from __future__ import annotations
from countershift.core.events import EventBus
from countershift.core.rng import Rng
from countershift.play.fight import Fight
from countershift.play.bots import BotFactory
from countershift.telemetry.behavior_tracker import BehaviorTracker
from countershift.telemetry.features import FeatureParams
from countershift.telemetry.logger import FightLogger
from countershift.modeling.dataset import ARCHETYPE_TO_STYLE

class SimulatedCorpusRunner:
    def __init__(self, cfg): self.cfg = cfg
    def run_fight(self, spec, i):
        archetype = spec.archetypes[i % len(spec.archetypes)]
        kind = {"berserker":"rusher", "turtle":"camper", "opportunist":"kiter", "balanced":"random"}.get(archetype, archetype)
        bus = EventBus(); bot = BotFactory.build(kind, Rng(spec.seed + i, "bots"), self.cfg)
        fight = Fight(self.cfg, bus=bus, player_controller=bot, player_kind=kind, seed=spec.seed+i,
                      fight_id=f"fight_{i:04d}", max_seconds=spec.fight_seconds)
        tracker = BehaviorTracker(bus, float(self.cfg.get("telemetry.sample_hz", 20)), float(self.cfg.get("telemetry.window_seconds", 6)), FeatureParams.from_config(self.cfg))
        logger = None
        if getattr(spec, "log", False):
            logger = FightLogger(__import__('pathlib').Path("data/fights"), fight.fight_id,
                                 {"fight_id": fight.fight_id, "seed": spec.seed+i, "player_kind": kind,
                                  "style_true": ARCHETYPE_TO_STYLE.get(archetype, "unknown"), "feature_schema": "1.1.0"})
            bus.subscribe(None, logger.log_event)
        rows = []; next_classify = float(spec.warmup_exclude_seconds)
        def observe(snap, dt):
            tracker.tick(snap, dt)
            if snap.t >= next_classify:
                pass
        fight.on_telemetry_tick = observe
        while fight.step():
            if fight.clock.now >= next_classify:
                fv = tracker.features(fight.clock.now)
                if fv is not None:
                    row = fv.to_row(); row.update({"fight_id": fight.fight_id, "seed": spec.seed+i, "bot_kind": kind,
                        "archetype": archetype, "style_label": ARCHETYPE_TO_STYLE.get(archetype, "unknown"),
                        "label_ambiguous": archetype in ("balanced", "random"), "alpha": 0.0,
                        "boss_policy": spec.boss_policies[i % len(spec.boss_policies)], "t_window": fv.window_end})
                    rows.append(row); next_classify += spec.classify_interval
                    if logger: logger.log_features(fv, fight.boss.mode.value, row["style_label"])
        if logger: logger.close({"outcome": fight.result().outcome.value, "duration": fight.result().duration})
        return rows

def generate_corpus(cfg, spec):
    from countershift.modeling.dataset import CorpusBuilder
    return CorpusBuilder().build(spec, SimulatedCorpusRunner(cfg))
