"""Headless sweep runner: the experiment engine behind every claim in the report.

WHY THIS EXISTS
    The proposal's evaluation clause: compare static vs adaptive over hundreds of
    fights. That requires a runner that can execute (policies x bots x seeds) quickly,
    deterministically, and dump rows a notebook can plot. This is it.

THE EXPERIMENT MATRIX
    policies : static_chase, static_ranged, static_shield, static_slam,
               rule_based, bandit_ucb, q_learning            (7)
    bots     : rusher, kiter, camper, random, blended, noisy_human   (6)
    seeds    : 0..N-1 (N>=20 for stats, 5 for smoke)               (20)
    => 840 fights for a full sweep. At ~3-8 ms/fight headless that is seconds.

    Plus a LEARNING CURVE run: same bot, q_learning, 30 sequential fights, one seed
    stream -> the "it improves" plot. Separate entry point because fights are no longer
    independent (that is the whole point).

DESIGN DECISIONS THAT MATTER
    * Fights are independent and parallelisable (multiprocessing.Pool). Learning curves
      are sequential by nature — keep them in their own runner.
    * Each fight gets its own logger directory; the sweep writes one index.csv.
    * Failures are recorded as rows with outcome=aborted, never swallowed: a silent
      exception in one cell of the matrix is the classic way to get a fake result.

STATUS: STUB — matrix agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime, timezone
import json

import pandas as pd

from countershift.core.config import Config
from countershift.core.events import EventBus
from countershift.core.rng import Rng
from countershift.evaluation.metrics import summarize
from countershift.play.ai_controller import AIController
from countershift.play.bots import BotFactory
from countershift.play.fight import Fight
from countershift.play.observation import Observation
from countershift.policy.guard import GuardConfig, PolicyFactory, PolicyGuard


@dataclass
class SweepSpec:
    policies: list[str] = field(default_factory=lambda: [
        "static_chase", "static_ranged", "static_shield", "static_slam",
        "rule_based", "bandit_ucb", "q_learning",
    ])
    bots: list[str] = field(default_factory=lambda: [
        "rusher", "kiter", "camper", "random", "blended", "noisy_human",
    ])
    seeds: list[int] = field(default_factory=lambda: list(range(20)))
    max_fight_seconds: float = 90.0
    out_dir: str = "data/sweeps"
    workers: int = 1                 # >1 -> multiprocessing
    save_logs: bool = True           # False for pure number-crunching speed
    config_path: str = "configs/base.yaml"

    def cells(self) -> int:
        return len(self.policies) * len(self.bots) * len(self.seeds)


class SweepRunner:
    """Runs the matrix and writes ``index.csv`` + a summary table.

    TODO(build):
        * ``run(spec) -> pd.DataFrame`` (the index)
        * ``_run_cell(policy, bot, seed) -> dict`` in a worker (pickle-safe args)
        * progress via tqdm on stderr only (stdout stays clean for piping)
        * ``summary(df) -> pd.DataFrame`` -> groupby(policy, bot) -> metrics.py
    """

    def __init__(self, spec: SweepSpec) -> None:
        self.spec = spec

    def run(self) -> pd.DataFrame:
        cells = [(policy, bot, seed, self.spec.max_fight_seconds,
                  self.spec.config_path, self.spec.save_logs, self.spec.out_dir)
                 for policy in self.spec.policies
                 for bot in self.spec.bots
                 for seed in self.spec.seeds]
        if self.spec.workers > 1 and len(cells) > 1:
            from multiprocessing import Pool
            with Pool(processes=self.spec.workers) as pool:
                rows = list(self._progress(pool.imap(_run_cell_safe, cells), len(cells)))
        else:
            rows = list(self._progress((_run_cell_safe(cell) for cell in cells), len(cells)))
        frame = pd.DataFrame(rows)
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out = Path(self.spec.out_dir) / run_id
        out.mkdir(parents=True, exist_ok=True)
        frame.to_csv(out / "index.csv", index=False)
        summarize(frame).to_csv(out / "summary.csv", index=False)
        (out / "meta.json").write_text(json.dumps({
            "run_id": run_id,
            "policies": self.spec.policies,
            "bots": self.spec.bots,
            "seeds": self.spec.seeds,
            "workers": self.spec.workers,
            "cells": len(cells),
            "style_source": "telemetry_rule_classifier",
            "config_path": self.spec.config_path,
        }, indent=2), encoding="utf-8")
        return frame

    @staticmethod
    def _progress(iterator, total: int):
        try:
            from tqdm import tqdm
            return tqdm(iterator, total=total, desc="CounterShift sweep", unit="fight")
        except ImportError:
            return iterator

    @staticmethod
    def _run_cell(policy: str, bot: str, seed: int,
                  max_fight_seconds: float = 90.0, config_path: str = "configs/base.yaml",
                  save_logs: bool = False, out_dir: str = "data/sweeps") -> dict:
        from countershift.core.config import Config, repo_root
        config_file = Path(config_path)
        if not config_file.is_absolute():
            config_file = repo_root() / config_file
        if not config_file.exists():
            config_file = repo_root() / "configs" / (config_path if str(config_path).endswith((".yaml", ".yml"))
                                                       else f"{config_path}.yaml")
        base_file = repo_root() / "configs" / "base.yaml"
        cfg = Config.load_merged(base_file, config_file) if config_file != base_file else Config.load(base_file)
        rng = Rng(seed, "evaluation")
        player = BotFactory.build(bot, rng.fork("bot"), cfg)
        fight = Fight(cfg, clock=None, bus=EventBus(), player_controller=player,
                      player_kind=bot, policy=policy, seed=seed,
                      fight_id=f"{policy}_{bot}_{seed}", max_seconds=max_fight_seconds)
        policy_obj = PolicyFactory.build(policy, cfg, seed=seed)
        style_true = {"rusher": "aggressive", "kiter": "hit_and_run", "camper": "defensive"}.get(bot, "")
        from countershift.telemetry.logger import FightLogger
        logger = None
        if save_logs:
            log_root = Path(out_dir) / "logs"
            logger = FightLogger(log_root, fight.fight_id or f"{policy}_{bot}_{seed}", {
                "fight_id": fight.fight_id or f"{policy}_{bot}_{seed}", "seed": seed,
                "policy": policy, "player_kind": bot, "style_true": style_true,
                "config_hash": cfg.cfg_hash(), "feature_schema": cfg.get("meta.feature_schema", "1.1.0"),
            })
        observation = Observation(cfg, bus=fight.bus, style_true=style_true, logger=logger)
        observation.attach(fight)
        controller = AIController(fight, policy_obj,
                                  PolicyGuard(GuardConfig.from_config(cfg)),
                                  observation, cfg)
        fight.attach_ai(controller)
        result = fight.run(max_seconds=max_fight_seconds)
        stats = controller.guard.stats()
        row = {"policy": policy, "bot": bot, "seed": seed,
               "outcome": result.outcome.value, "duration": result.duration,
               "boss_dmg": result.damage_dealt, "player_dmg": result.damage_taken,
               "switches": result.switches, "mode_counts": result.mode_counts,
               "style_counts": result.style_counts,
               "guard_blocks": sum(v for k, v in stats.items() if k not in {"accepted", "decisions", "explorations", "explore_rate"}),
               "guard_accepted": stats.get("accepted", 0),
               "converge_time": controller.converge_time,
               "style_acc": controller.style_correct / controller.style_observations if controller.style_observations else 0.0,
               "counter_accuracy": controller.counter_matches / controller.counter_decisions if controller.counter_decisions else 0.0,
               "aborted": False, "error": ""}
        row["damage_ratio"] = result.damage_dealt / result.damage_taken if result.damage_taken else 0.0
        row["explore_rate"] = stats.get("explore_rate", 0.0)
        import math
        total_mode = sum(result.mode_counts.values())
        row["mode_entropy"] = (-sum((v / total_mode) * math.log(v / total_mode)
                                     for v in result.mode_counts.values() if v > 0)
                                if total_mode else 0.0)
        row["style_source"] = "telemetry_rule_classifier"
        if logger:
            logger.close({"outcome": result.outcome.value, "duration": result.duration,
                          "damage_dealt": result.damage_dealt, "damage_taken": result.damage_taken})
        return row


def _run_cell_safe(cell: tuple) -> dict:
    """Pickle-safe worker wrapper that records failures as evidence rows."""
    policy, bot, seed, max_seconds, config_path, save_logs, out_dir = cell
    try:
        return SweepRunner._run_cell(policy, bot, seed, max_seconds, config_path, save_logs, out_dir)
    except Exception as exc:
        return {"policy": policy, "bot": bot, "seed": seed,
                "outcome": "aborted", "error": str(exc), "aborted": True}


class LearningCurveRunner:
    """Sequential fights with a persistent learner -> per-fight performance over time.

    TODO(build):
        * ``run(policy_kind, bot, fights=30, seed=0) -> pd.DataFrame``
        * one row per fight: fight_idx, outcome, duration, boss_dmg, player_dmg,
          explore_rate, mode_entropy, and (for bandit/q) the argmax mode per style
        * supports checkpointing the learned state every K fights (so a crash does not
          cost a 30-fight run) — and those checkpoints become the report figures
    """

    def run(self, policy_kind: str, bot: str, fights: int = 30, seed: int = 0,
            checkpoint_every: int = 5,
            checkpoint_dir: str | Path = "data/checkpoints",
            config_path: str = "configs/base.yaml") -> pd.DataFrame:
        rows = []
        policy_obj = None
        for index in range(fights):
            from countershift.core.config import repo_root
            requested = Path(config_path)
            if not requested.is_absolute():
                requested = repo_root() / requested
            if not requested.exists():
                requested = repo_root() / "configs" / (config_path if str(config_path).endswith((".yaml", ".yml"))
                                                         else f"{config_path}.yaml")
            base = repo_root() / "configs" / "base.yaml"
            cfg = Config.load_merged(base, requested) if requested != base else Config.load(base)
            rng = Rng(seed + index, "curve")
            player = BotFactory.build(bot, rng.fork("bot"), cfg)
            fight = Fight(cfg, bus=EventBus(), player_controller=player,
                          player_kind=bot, policy=policy_kind, seed=seed + index)
            if policy_obj is None:
                policy_obj = PolicyFactory.build(policy_kind, cfg, seed=seed)
                persist = cfg.get(f"policy.{('bandit' if policy_kind.startswith('bandit') else 'qlearning')}.persist", "")
                if persist and Path(persist).exists() and hasattr(policy_obj, "load"):
                    policy_obj.load(persist)
            observation = Observation(cfg, bus=fight.bus, style_true=bot)
            observation.attach(fight)
            controller = AIController(fight, policy_obj,
                                      PolicyGuard(GuardConfig.from_config(cfg)),
                                      observation, cfg)
            fight.attach_ai(controller)
            result = fight.run()
            rows.append({"fight_idx": index, "policy": policy_kind, "bot": bot,
                         "outcome": result.outcome.value, "duration": result.duration,
                         "boss_dmg": result.damage_dealt, "player_dmg": result.damage_taken,
                         "mode_counts": result.mode_counts,
                         "guard_accepted": controller.guard.stats().get("accepted", 0),
                         "explore_rate": controller.guard.stats().get("explore_rate", 0.0),
                         "style_source": "telemetry_rule_classifier"})
            persist = cfg.get(f"policy.{('bandit' if policy_kind.startswith('bandit') else 'qlearning')}.persist", "")
            if persist and hasattr(policy_obj, "save"):
                policy_obj.save(str(persist))
            if checkpoint_every > 0 and (index + 1) % checkpoint_every == 0 \
                    and hasattr(policy_obj, "save"):
                target = Path(checkpoint_dir) / f"{policy_kind}_{bot}_{index + 1}.json"
                policy_obj.save(str(target))
        return pd.DataFrame(rows)
