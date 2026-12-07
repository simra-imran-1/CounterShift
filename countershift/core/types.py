"""Shared vocabulary for the whole game. No logic, no imports beyond stdlib.

WHY THIS EXISTS
    Every subsystem (combat, telemetry, modeling, policy, render) must agree on the
    same enums and the same *frame-boundary* snapshot objects. Defining them in one
    leaf module stops circular imports and stops "is it a string or an enum?" bugs.

CONVENTIONS
    * Everything temporal is in SECONDS (float), never frames.
    * Positions are pixels in arena space; ``Vec2`` is a plain tuple alias for speed —
      the simulation is tiny, so readability beats micro-optimisation. If profiling
      later says otherwise, swap in a small dataclass with __slots__.
    * Enums are ``str, Enum`` so they serialise to JSON and CSV without conversion.

STATUS: STUB — shapes agreed, bodies pending.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TypeAlias

Vec2: TypeAlias = tuple[float, float]


# --------------------------------------------------------------------------- #
# Player model
# --------------------------------------------------------------------------- #
class PlayerStyle(str, Enum):
    """Output label of the player-style classifier."""

    AGGRESSIVE = "aggressive"      # closes distance, attacks constantly, dodges rarely
    DEFENSIVE = "defensive"        # keeps range, waits for openings, dodges a lot
    HIT_AND_RUN = "hit_and_run"    # burst in, strike, retreat — the hard one
    UNKNOWN = "unknown"            # warm-up / not enough window data yet


class BossMode(str, Enum):
    """The boss's behavior modes == the agent's actions."""

    CHASE = "chase"        # melee pressure, closes distance, telegraph -> swipe
    RANGED = "ranged"      # keeps distance, fires projectiles
    SHIELD = "shield"      # defensive stance, blocks/reduces damage, counter-attacks
    SLAM = "slam"          # area attack with wind-up telegraph, deny space
    REPOSITION = "reposition"  # neutral/transition mode (between committed modes)


# --------------------------------------------------------------------------- #
# Player "personality" archetypes used by bots + (later) an EMA of the human
# --------------------------------------------------------------------------- #
class Archetype(str, Enum):
    BERSERKER = "berserker"        # very aggressive, greedy, low dodge
    TURTLE = "turtle"              # defensive, high dodge, punishes whiffs
    OPPORTUNIST = "opportunist"    # hit-and-run, reads telegraphs
    BALANCED = "balanced"          # human-average baseline


# --------------------------------------------------------------------------- #
# Actions
# --------------------------------------------------------------------------- #
class Action(str, Enum):
    MOVE = "move"
    ATTACK = "attack"
    DODGE = "dodge"
    IDLE = "idle"


class FightPhase(str, Enum):
    WARMUP = "warmup"      # AI observes, does not adapt
    ADAPTING = "adapting"  # full loop active
    FINISHED = "finished"


class Outcome(str, Enum):
    PLAYER_WIN = "player_win"
    BOSS_WIN = "boss_win"
    DRAW = "draw"          # timeout / mutual death
    ABORTED = "aborted"


# --------------------------------------------------------------------------- #
# Snapshot objects — the ONLY data that crosses a module boundary per frame
# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class PlayerSnapshot:
    """What a player (human or bot) looks like to the rest of the game this frame."""

    pos: Vec2
    vel: Vec2
    hp: float
    max_hp: float
    facing: Vec2
    is_dodging: bool
    dodge_cd_remaining: float
    attack_cd_remaining: float
    last_action: Action


@dataclass(slots=True)
class BossSnapshot:
    pos: Vec2
    vel: Vec2
    hp: float
    max_hp: float
    mode: BossMode
    mode_elapsed: float
    telegraph_active: bool
    telegraph_remaining: float
    telegraph_fraction: float  # 0 at the start of a wind-up, 1 when it fires
    is_vulnerable: bool       # true during shield drop / post-slam recovery


@dataclass(slots=True)
class WorldSnapshot:
    """Everything needed to render, log, or decide — immutable per tick."""

    t: float
    arena_w: float
    arena_h: float
    player: PlayerSnapshot
    boss: BossSnapshot
    projectiles: tuple["ProjectileSnapshot", ...] = field(default_factory=tuple)
    phase: FightPhase = FightPhase.WARMUP


@dataclass(slots=True)
class ProjectileSnapshot:
    pos: Vec2
    vel: Vec2
    radius: float
    friendly: bool   # True = player-owned
    lethal: bool


# --------------------------------------------------------------------------- #
# Wire format for the AI decision boundary
# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class Decision:
    """What the adaptation layer returns to the boss FSM each control tick."""

    mode: BossMode
    confidence: float          # 0..1, shown in the debug HUD
    reason: str                # human-readable, shown in HUD + logs
    player_style: PlayerStyle  # what it believed when it decided
    policy_name: str           # "rule_based" | "bandit_ucb" | "q_learning" ...
    exploratory: bool = False
    requires_windup: bool = True
