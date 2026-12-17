"""Headless sweep runner: the experiment engine behind every claim in the report.

WHY THIS EXISTS
    The proposal's evaluation clause: compare static vs adaptive over hundreds of
    fights. That requires a runner that can execute (policies x bots x seeds) quickly,
    deterministically, and dump rows a notebook can plot. This is it.

THE EXPERIMENT MATRIX
    policies : static_chase, static_ranged, static_shield, static_slam,
               rule_based, q_learning                         (6)
    bots     : rusher, kiter, camper, random                 (4)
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

STATUS: implemented headless evaluation matrix.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from countershift.core.config import Config
from countershift.core.events import EventBus
from countershift.core.rng import Rng
from countershift.core.types import PlayerStyle
from countershift.evaluation.metrics import summarize
from countershift.play.ai_controller import AIController
from countershift.play.bots import BotFactory
from countershift.play.fight import Fight
from countershift.play.observation import Observation
from countershift.policy.policies import build_policy


@dataclass
class SweepSpec:
    policies: list[str] = field(
        default_factory=lambda: [
            "static_chase",
            "static_ranged",
            "static_shield",
            "static_slam",
            "rule_based",
            "q_learning",
        ]
    )
    bots: list[str] = field(
        default_factory=lambda: [
            "rusher",
            "kiter",
            "camper",
            "random",
        ]
    )
    seeds: list[int] = field(default_factory=lambda: list(range(20)))
    max_fight_seconds: float = 90.0
    out_dir: str = "results"
    workers: int = 1  # >1 -> multiprocessing
    save_logs: bool = True  # False for pure number-crunching speed
    config_path: str = "configs/base.yaml"
    difficulty: str = "medium"
    tier: str = "regular"
    classifier: str | None = None
    q_table_path: str | None = None

    def cells(self) -> int:
        return len(self.policies) * len(self.bots) * len(self.seeds)


class SweepRunner:
    """Runs the matrix and writes ``index.csv`` + a summary table.

    Implementation details:
        * ``run(spec) -> pd.DataFrame`` (the index)
        * ``_run_cell(policy, bot, seed) -> dict`` in a worker (pickle-safe args)
        * progress via tqdm on stderr only (stdout stays clean for piping)
        * ``summary(df) -> pd.DataFrame`` -> groupby(policy, bot) -> metrics.py
    """

    def __init__(self, spec: SweepSpec) -> None:
        self.spec = spec

    def run(self) -> pd.DataFrame:
        cells = [
            (
                policy,
                bot,
                seed,
                self.spec.max_fight_seconds,
                self.spec.config_path,
                self.spec.save_logs,
                self.spec.out_dir,
                self.spec.difficulty,
                self.spec.tier,
                self.spec.classifier,
                self.spec.q_table_path,
            )
            for policy in self.spec.policies
            for bot in self.spec.bots
            for seed in self.spec.seeds
        ]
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
        (out / "meta.json").write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "policies": self.spec.policies,
                    "bots": self.spec.bots,
                    "seeds": self.spec.seeds,
                    "workers": self.spec.workers,
                    "cells": len(cells),
                    "classifier": (
                        str(frame["classifier"].iloc[0]) if "classifier" in frame else "unknown"
                    ),
                    "config_path": self.spec.config_path,
                    "difficulty": self.spec.difficulty,
                    "tier": self.spec.tier,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return frame

    @staticmethod
    def _progress(iterator, total: int):
        try:
            from tqdm import tqdm

            return tqdm(iterator, total=total, desc="CounterShift sweep", unit="fight")
        except ImportError:
            return iterator

    @staticmethod
    def _run_cell(
        policy: str,
        bot: str,
        seed: int,
        max_fight_seconds: float = 90.0,
        config_path: str = "configs/base.yaml",
        save_logs: bool = False,
        out_dir: str = "data/sweeps",
        difficulty: str = "medium",
        tier: str = "regular",
        classifier: str | None = None,
        q_table_path: str | None = None,
    ) -> dict:
        from countershift.core.config import Config, repo_root

        config_file = Path(config_path)
        if not config_file.is_absolute():
            config_file = repo_root() / config_file
        if not config_file.exists():
            config_file = (
                repo_root()
                / "configs"
                / (
                    config_path
                    if str(config_path).endswith((".yaml", ".yml"))
                    else f"{config_path}.yaml"
                )
            )
        base_file = repo_root() / "configs" / "base.yaml"
        cfg = (
            Config.load_merged(base_file, config_file)
            if config_file != base_file
            else Config.load(base_file)
        )
        cfg = cfg.with_difficulty(difficulty)
        if classifier:
            cfg = cfg.with_overrides({"modeling.classifier": classifier})
        rng = Rng(seed, "evaluation")
        player = BotFactory.build(bot, rng.fork("bot"), cfg, tier=tier)
        fight = Fight(
            cfg,
            clock=None,
            bus=EventBus(),
            player_controller=player,
            player_kind=bot,
            policy=policy,
            seed=seed,
            fight_id=f"{policy}_{bot}_{seed}",
            max_seconds=max_fight_seconds,
        )
        policy_obj = build_policy(policy, cfg, seed=seed)
        if policy == "q_learning":
            policy_obj.greedy = True
            trained = Path(q_table_path or "results/q_table.json")
            if trained.exists():
                policy_obj.load(str(trained))
                policy_obj.epsilon = 0.0
        style_true = {"rusher": "aggressive", "kiter": "hit_and_run", "camper": "defensive"}.get(
            bot, ""
        )
        from countershift.telemetry.logger import FightLogger

        logger = None
        if save_logs:
            log_root = Path(out_dir) / "logs"
            logger = FightLogger(
                log_root,
                fight.fight_id or f"{policy}_{bot}_{seed}",
                {
                    "fight_id": fight.fight_id or f"{policy}_{bot}_{seed}",
                    "seed": seed,
                    "policy": policy,
                    "player_kind": bot,
                    "style_true": style_true,
                    "config_hash": cfg.cfg_hash(),
                    "feature_schema": cfg.get("meta.feature_schema", "1.2.0"),
                },
            )
        observation = Observation(
            cfg, bus=fight.bus, style_true=style_true, logger=logger, session="bot"
        )
        observation.attach(fight)
        controller = AIController(
            fight, policy_obj, observation, cfg
        )
        fight.attach_ai(controller)
        result = fight.run(max_seconds=max_fight_seconds)
        row = {
            "policy": policy,
            "bot": bot,
            "seed": seed,
            "outcome": result.outcome.value,
            "duration": result.duration,
            "difficulty": difficulty,
            "tier": tier,
            "player_max_hp": result.player_max_hp,
            "boss_max_hp": result.boss_max_hp,
            "boss_dmg": result.damage_dealt,
            "player_dmg": result.damage_taken,
            "dmg_by_boss": result.damage_dealt,
            "dmg_by_player": result.damage_taken,
            "switches": result.switches,
            "switches_ai": result.switches,
            "switches_self": 0,
            "ai_switches_per_sec": result.switches / max(result.duration, 1e-9),
            "mode_counts": result.mode_counts,
            "style_counts": result.style_counts,
            "converge_time": controller.converge_time,
            "style_acc": controller.style_correct / controller.style_observations
            if style_true and controller.style_observations
            else float("nan"),
            "style_unknown_frac": controller.style_unknown_ticks / max(1, controller.style_ticks),
            "converged": controller.converged,
            "counter_accuracy": controller.counter_matches / controller.counter_decisions
            if controller.counter_decisions
            else float("nan"),
            "aborted": False,
            "error": "",
        }
        row["damage_ratio"] = (
            result.damage_dealt / result.damage_taken if result.damage_taken else float("nan")
        )
        row["advantage"] = result.damage_dealt / max(
            result.player_max_hp, 1e-9
        ) - result.damage_taken / max(result.boss_max_hp, 1e-9)
        row["advantage_rate"] = row["advantage"] / max(result.duration, 1e-9)
        row["advantage_at_cap"] = row["advantage"]
        row["adaptation_seconds"] = float("nan")
        if bot == "shifter" and hasattr(player, "_switch_at"):
            switch_at = float(player._switch_at)
            matches = [
                t for t, style in controller.style_transitions
                if t >= switch_at and style == PlayerStyle.DEFENSIVE
            ]
            if matches:
                row["adaptation_seconds"] = max(0.0, min(matches) - switch_at)
        row["time_to_50pct_boss_progress"] = (
            result.time_to_50pct_boss_progress
            if result.time_to_50pct_boss_progress is not None
            else float("nan")
        )
        row["time_to_kill"] = (
            result.duration if result.outcome.value == "boss_win" else float("nan")
        )
        snapshot = policy_obj.snapshot_state() if hasattr(policy_obj, "snapshot_state") else {}
        row["explore_rate"] = snapshot.get("explorations", 0) / max(
            1, snapshot.get("decisions", 0)
        )
        import math

        total_mode = sum(result.mode_counts.values())
        row["mode_entropy"] = (
            -sum(
                (v / total_mode) * math.log(v / total_mode)
                for v in result.mode_counts.values()
                if v > 0
            )
            if total_mode
            else 0.0
        )
        row["classifier"] = observation.classifier_name
        row["style_source"] = f"telemetry_{observation.classifier_name}"
        if logger:
            logger.close(
                {
                    "outcome": result.outcome.value,
                    "duration": result.duration,
                    "damage_dealt": result.damage_dealt,
                    "damage_taken": result.damage_taken,
                }
            )
        return row


def _run_cell_safe(cell: tuple) -> dict:
    """Pickle-safe worker wrapper that records failures as evidence rows."""
    if len(cell) == 7:  # compatibility for callers using the pre-difficulty worker tuple
        policy, bot, seed, max_seconds, config_path, save_logs, out_dir = cell
        difficulty, tier, classifier, q_table_path = "medium", "regular", None, None
    elif len(cell) == 9:
        policy, bot, seed, max_seconds, config_path, save_logs, out_dir, difficulty, tier = cell
        classifier, q_table_path = None, None
    elif len(cell) == 10:
        (
            policy,
            bot,
            seed,
            max_seconds,
            config_path,
            save_logs,
            out_dir,
            difficulty,
            tier,
            classifier,
        ) = cell
        q_table_path = None
    else:
        (
            policy,
            bot,
            seed,
            max_seconds,
            config_path,
            save_logs,
            out_dir,
            difficulty,
            tier,
            classifier,
            q_table_path,
        ) = cell
    try:
        return SweepRunner._run_cell(
            policy,
            bot,
            seed,
            max_seconds,
            config_path,
            save_logs,
            out_dir,
            difficulty,
            tier,
            classifier,
            q_table_path,
        )
    except Exception as exc:
        return {
            "policy": policy,
            "bot": bot,
            "seed": seed,
            "difficulty": difficulty,
            "tier": tier,
            "outcome": "aborted",
            "error": str(exc),
            "aborted": True,
        }


class LearningCurveRunner:
    """Sequential fights with a persistent learner -> per-fight performance over time.

    Sequential training details:
        * ``run(policy_kind, bot, fights=30, seed=0) -> pd.DataFrame``
        * one row per fight: fight_idx, outcome, duration, boss_dmg, player_dmg,
          explore_rate and mode entropy for the learner
        * supports checkpointing the learned state every K fights (so a crash does not
          cost a 30-fight run) — and those checkpoints become the report figures
    """

    def run(
        self,
        policy_kind: str,
        bot: str | list[str],
        fights: int = 30,
        seed: int = 0,
        checkpoint_every: int = 5,
        checkpoint_dir: str | Path = "data/checkpoints",
        config_path: str = "configs/base.yaml",
        difficulty: str | None = None,
        fresh: bool = False,
        state_path: str | Path | None = None,
    ) -> pd.DataFrame:
        rows = []
        policy_obj = None
        for index in range(fights):
            current_bot = bot[index % len(bot)] if isinstance(bot, list) else bot
            from countershift.core.config import repo_root

            requested = Path(config_path)
            if not requested.is_absolute():
                requested = repo_root() / requested
            if not requested.exists():
                requested = (
                    repo_root()
                    / "configs"
                    / (
                        config_path
                        if str(config_path).endswith((".yaml", ".yml"))
                        else f"{config_path}.yaml"
                    )
                )
            base = repo_root() / "configs" / "base.yaml"
            cfg = Config.load_merged(base, requested) if requested != base else Config.load(base)
            cfg = cfg.with_difficulty(difficulty)
            rng = Rng(seed + index, "curve")
            player = BotFactory.build(current_bot, rng.fork("bot"), cfg)
            fight = Fight(
                cfg,
                bus=EventBus(),
                player_controller=player,
                player_kind=current_bot,
                policy=policy_kind,
                seed=seed + index,
            )
            if policy_obj is None:
                policy_obj = build_policy(policy_kind, cfg, seed=seed)
                persist = cfg.get("policy.qlearning.persist", "")
                if not fresh and persist and Path(persist).exists() and hasattr(policy_obj, "load"):
                    policy_obj.load(persist)
            observation = Observation(cfg, bus=fight.bus, style_true=current_bot)
            observation.attach(fight)
            controller = AIController(
                fight, policy_obj, observation, cfg
            )
            fight.attach_ai(controller)
            result = fight.run()
            rows.append(
                {
                    "fight_idx": index,
                    "policy": policy_kind,
                    "bot": current_bot,
                    "outcome": result.outcome.value,
                    "duration": result.duration,
                    "difficulty": cfg.get(
                        "difficulty.selected", difficulty or cfg.get("difficulty.default", "medium")
                    ),
                    "player_max_hp": result.player_max_hp,
                    "boss_max_hp": result.boss_max_hp,
                    "boss_dmg": result.damage_dealt,
                    "player_dmg": result.damage_taken,
                    "dmg_by_boss": result.damage_dealt,
                    "dmg_by_player": result.damage_taken,
                    "advantage": result.damage_dealt / max(result.player_max_hp, 1e-9)
                    - result.damage_taken / max(result.boss_max_hp, 1e-9),
                    "mode_counts": result.mode_counts,
                    "explore_rate": (
                        policy_obj.snapshot_state().get("explorations", 0)
                        / max(1, policy_obj.snapshot_state().get("decisions", 0))
                        if hasattr(policy_obj, "snapshot_state")
                        else 0.0
                    ),
                    "classifier": observation.classifier_name,
                    "style_source": f"telemetry_{observation.classifier_name}",
                }
            )
            if (
                checkpoint_every > 0
                and (index + 1) % checkpoint_every == 0
                and hasattr(policy_obj, "save")
            ):
                target = Path(checkpoint_dir) / f"{policy_kind}_{bot}_{index + 1}.json"
                policy_obj.save(str(target))
        if state_path is not None and policy_obj is not None and hasattr(policy_obj, "save"):
            policy_obj.save(str(state_path))
        elif policy_obj is not None and hasattr(policy_obj, "save"):
            persist = cfg.get("policy.qlearning.persist", "")
            if persist:
                policy_obj.save(str(persist))
        return pd.DataFrame(rows)
