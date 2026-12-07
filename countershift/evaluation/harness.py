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
        cells = [(policy, bot, seed, self.spec.max_fight_seconds)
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
                  max_fight_seconds: float = 90.0) -> dict:
        from countershift.core.config import load_config
        cfg = load_config("base")
        rng = Rng(seed, "evaluation")
        player = BotFactory.build(bot, rng.fork("bot"), cfg)
        fight = Fight(cfg, clock=None, bus=EventBus(), player_controller=player,
                      player_kind=bot, policy=policy, seed=seed)
        policy_obj = PolicyFactory.build(policy, cfg, seed=seed)
        observation = Observation(cfg, bus=fight.bus, style_true=bot)
        observation.attach(fight)
        controller = AIController(fight, policy_obj,
                                  PolicyGuard(GuardConfig.from_config(cfg)),
                                  observation, cfg)
        fight.attach_ai(controller)
        result = fight.run(max_seconds=max_fight_seconds)
        row = {"policy": policy, "bot": bot, "seed": seed,
               "outcome": result.outcome.value, "duration": result.duration,
               "boss_dmg": result.damage_dealt, "player_dmg": result.damage_taken,
               "switches": result.switches, "mode_counts": result.mode_counts}
        row["damage_ratio"] = result.damage_dealt / result.damage_taken if result.damage_taken else 0.0
        row["guard_accepted"] = controller.guard.stats().get("accepted", 0)
        row["explore_rate"] = controller.guard.stats().get("explore_rate", 0.0)
        row["style_source"] = "telemetry_rule_classifier"
        return row


def _run_cell_safe(cell: tuple[str, str, int, float]) -> dict:
    """Pickle-safe worker wrapper that records failures as evidence rows."""
    policy, bot, seed, max_seconds = cell
    try:
        return SweepRunner._run_cell(policy, bot, seed, max_seconds)
    except Exception as exc:
        return {"policy": policy, "bot": bot, "seed": seed,
                "outcome": "aborted", "error": str(exc)}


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
            checkpoint_dir: str | Path = "data/checkpoints") -> pd.DataFrame:
        rows = []
        policy_obj = None
        for index in range(fights):
            cfg = Config.load("configs/base.yaml")
            rng = Rng(seed + index, "curve")
            player = BotFactory.build(bot, rng.fork("bot"), cfg)
            fight = Fight(cfg, bus=EventBus(), player_controller=player,
                          player_kind=bot, policy=policy_kind, seed=seed + index)
            policy_obj = policy_obj or PolicyFactory.build(policy_kind, cfg, seed=seed)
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
            if checkpoint_every > 0 and (index + 1) % checkpoint_every == 0 \
                    and hasattr(policy_obj, "save"):
                target = Path(checkpoint_dir) / f"{policy_kind}_{bot}_{index + 1}.json"
                policy_obj.save(str(target))
        return pd.DataFrame(rows)
