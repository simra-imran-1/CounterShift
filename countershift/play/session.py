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

from dataclasses import dataclass, field
from pathlib import Path

from countershift.core.config import Config
from countershift.play.fight import FightResult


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
        self.history: list[FightResult] = field(default_factory=list)  # type: ignore[assignment]

    def run(self) -> list[FightResult]:
        raise NotImplementedError("Session.run")

    def summary(self) -> dict:
        raise NotImplementedError

    def save(self, path: Path | None = None) -> None:
        raise NotImplementedError

    def load(self, path: Path | None = None) -> None:
        raise NotImplementedError
