"""A play session: one or many fights, with cross-fight learning and persistence.

WHY THIS EXISTS
    Three things span fights and must not live inside ``Fight``:
      * the learning memory (Q-table / bandit table) and its epsilon schedule,
      * the save/load of that memory between sessions,
      * the "campaign" view a demo needs: fight N of M, cumulative stats, a screen
        between fights showing what the boss learned.

    Separation: ``Fight`` is one organism; ``Session`` is the lab notebook around it.

DEMO MODE ("the 20-fight campaign")
    The most compelling single clip for the presentation is: run the same bot 20 times,
    show the adaptive boss's win rate climb while the static boss's stays flat. That is
    a ``Session`` with ``policy_kind=q_learning``, ``persist=True``, bot held fixed.
    Everything needed for that plot comes from ``Session.history``.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from countershift.core.config import Config, load_config
from countershift.core.events import EventBus
from countershift.core.rng import Rng
from countershift.core.types import Outcome
from countershift.play.ai_controller import AIController
from countershift.play.bots import BotFactory
from countershift.play.fight import Fight, FightResult
from countershift.play.observation import Observation
from countershift.policy.guard import GuardConfig, PolicyFactory, PolicyGuard
from countershift.telemetry.features import FEATURE_SCHEMA_VERSION


@dataclass
class SessionConfig:
    policy_kind: str = "rule_based"
    player_kind: str = "human"
    seed: int = 0
    fights: int = 1
    headless: bool = True
    persist_policy: bool = True
    policy_path: str = "models/policy_state.json"
    log_dir: str = "data/fights"
    difficulty: str | None = None
    fresh: bool = False


class Session:
    """Runs fights, accumulates history, persists learned state.

    TODO(build):
        * ``__init__(cfg: SessionConfig, game_cfg: Config)`` -> build policy, logger,
          and (if persist) load learned state read-only for the demo path
        * ``run()`` -> iterate fights, seeding each deterministically (seed + i),
          collecting FightResult, saving state after each fight when training
        * ``history`` -> list[FightResult] / DataFrame for plotting
        * ``summary()`` -> win rate, mean duration, mean converge time
        * ``save()`` / ``load()`` -> policy state + session metadata (policy version!)
        * on load, refuse a policy file whose FEATURE_SCHEMA_VERSION mismatches.
    """

    def __init__(self, cfg: SessionConfig, game_cfg: Config | None = None) -> None:
        self.cfg = cfg
        self.game_cfg = game_cfg
        self.history: list[FightResult] = []
        raw_cfg = game_cfg or load_config("base")
        selected_difficulty = cfg.difficulty or raw_cfg.get("difficulty.selected")
        self.game_cfg = raw_cfg.with_difficulty(selected_difficulty)
        self.policy = PolicyFactory.build(cfg.policy_kind, self.game_cfg, seed=cfg.seed)
        if cfg.persist_policy and not cfg.fresh and Path(cfg.policy_path).exists():
            try:
                saved = json.loads(Path(cfg.policy_path).read_text(encoding="utf-8"))
                if "schema" in saved or "policy_state" in saved:
                    self.load(Path(cfg.policy_path))
                elif hasattr(self.policy, "load"):
                    self.policy.load(cfg.policy_path)
            except (OSError, json.JSONDecodeError):
                pass

    def run(self) -> list[FightResult]:
        for index in range(self.cfg.fights):
            seed = self.cfg.seed + index
            bus = EventBus()
            player = None
            if self.cfg.player_kind != "human":
                player = BotFactory.build(
                    self.cfg.player_kind, Rng(seed, "session/bot"), self.game_cfg
                )
            fight = Fight(
                self.game_cfg,
                bus=bus,
                player_controller=player,
                player_kind=self.cfg.player_kind,
                policy=self.cfg.policy_kind,
                seed=seed,
                fight_id=f"session_{seed:06d}",
            )
            observation = Observation(self.game_cfg, bus=bus)
            observation.attach(fight)
            controller = AIController(
                fight,
                self.policy,
                PolicyGuard(GuardConfig.from_config(self.game_cfg)),
                observation,
                self.game_cfg,
            )
            fight.attach_ai(controller)
            result = fight.run()
            self.history.append(result)
            if self.cfg.persist_policy:
                self.save(Path(self.cfg.policy_path))
        return self.history

    def summary(self) -> dict:
        if not self.history:
            return {"fights": 0, "boss_win_rate": 0.0, "player_win_rate": 0.0, "mean_duration": 0.0}
        return {
            "fights": len(self.history),
            "boss_win_rate": sum(r.outcome.value == "boss_win" for r in self.history)
            / len(self.history),
            "player_win_rate": sum(r.outcome.value == "player_win" for r in self.history)
            / len(self.history),
            "mean_duration": sum(r.duration for r in self.history) / len(self.history),
        }

    def save(self, path: Path | None = None) -> None:
        target = Path(path or self.cfg.policy_path)
        payload = {
            "schema": FEATURE_SCHEMA_VERSION,
            "feature_schema": FEATURE_SCHEMA_VERSION,
            "config_hash": self.game_cfg.cfg_hash(),
            "difficulty": self.game_cfg.get("difficulty.selected", "medium"),
            "policy_kind": self.cfg.policy_kind,
            "session": self.summary(),
            "history": [
                {"seed": r.seed, "outcome": r.outcome.value, "duration": r.duration}
                for r in self.history
            ],
        }
        if hasattr(self.policy, "snapshot_state"):
            payload["policy_state"] = self.policy.snapshot_state()
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(target)

    def load(self, path: Path | None = None) -> None:
        import warnings

        target = Path(path or self.cfg.policy_path)
        payload = json.loads(target.read_text(encoding="utf-8"))
        if (
            payload.get("schema") != FEATURE_SCHEMA_VERSION
            or payload.get("feature_schema", payload.get("schema")) != FEATURE_SCHEMA_VERSION
        ):
            warnings.warn(
                "session feature schema mismatch; starting fresh", RuntimeWarning, stacklevel=2
            )
            self.history.clear()
            return
        if payload.get("policy_kind", self.cfg.policy_kind) != self.cfg.policy_kind:
            warnings.warn(
                "session policy kind mismatch; starting fresh", RuntimeWarning, stacklevel=2
            )
            self.history.clear()
            return
        if payload.get("config_hash") not in (None, self.game_cfg.cfg_hash()):
            warnings.warn("session config mismatch; starting fresh", RuntimeWarning, stacklevel=2)
            self.history.clear()
            return
        self.history = [
            FightResult(
                seed=int(item.get("seed", 0)),
                policy=self.cfg.policy_kind,
                outcome=Outcome(str(item.get("outcome", Outcome.DRAW.value))),
                duration=float(item.get("duration", 0.0)),
            )
            for item in payload.get("history", [])
        ]
        state = payload.get("policy_state")
        if state is not None and hasattr(self.policy, "table"):
            if self.cfg.policy_kind.startswith("bandit"):
                from countershift.policy.bandit_policy import BanditTable

                self.policy.table = BanditTable.from_json(state.get("table", {}))
            elif self.cfg.policy_kind == "q_learning":
                from countershift.policy.qlearning import QTable

                self.policy.table = QTable.from_json(state.get("table", {}))
                self.policy.epsilon = float(state.get("epsilon", self.policy.eps0))
                self.policy.fight_index = int(state.get("fight_index", 0))
