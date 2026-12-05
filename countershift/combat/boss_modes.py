"""The four boss behavior modes — one class each, registered by BossMode.

WHY THIS EXISTS
    The FSM from the proposal lives here: each mode is an isolated state machine with
    its own timers, telegraphs, and exit conditions. Isolating them means the AI layer
    only ever picks a *mode name*; it never touches movement math. It also means a
    teammate can rebalance a single mode without reading the policy code, and that
    each mode is unit-testable in isolation ("does slam telegraph before it damages?").

CONTRACT
    Every mode implements:

        on_enter(boss, world)             -> set timers, play the "tell"
        tick(boss, world, dt) -> BossMode | None   -> act; optionally self-exit
        on_exit(boss, world)              -> clean up (drop shield, cancel telegraph)

    ``tick`` returning a mode is the mode's own opinion; the policy layer has final say
    unless the mode is in a locked phase (mid-slam is always allowed to finish). Rules:

        * A committed attack (slam active, melee active) ALWAYS completes.
        * Shield can be broken early by enough damage (feels earned, not arbitrary).
        * Ranged never fires without a visible wind-up.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from countershift.core.types import BossMode, WorldSnapshot


class BossModeBase:
    """Common interface + shared helpers for the four modes."""

    mode: BossMode

    def on_enter(self, boss: "Boss", world: WorldSnapshot) -> None:  # noqa: F821
        raise NotImplementedError

    def tick(self, boss: "Boss", world: WorldSnapshot, dt: float) -> BossMode | None:  # noqa: F821
        raise NotImplementedError

    def on_exit(self, boss: "Boss", world: WorldSnapshot) -> None:  # noqa: F821
        raise NotImplementedError

    # --- shared helpers -----------------------------------------------------
    def _face_and_close(self, boss: "Boss", target, speed: float, dt: float) -> None:  # noqa: F821
        raise NotImplementedError

    def _kite_to_range(self, boss: "Boss", target, ideal: float, speed: float, dt: float) -> None:  # noqa: F821
        """Approach if too far, back off if too close, strafe when in the band."""
        raise NotImplementedError


class ChaseMode(BossModeBase):
    """Melee pressure. Closes distance, telegraph (0.45 s flash) -> swipe arc.

    COUNTERS: aggressive/berserker players who stand and trade.
    BEATEN BY: hit-and-run players who bait the swipe and punish the recovery.
    """

    mode = BossMode.CHASE

    # TODO(build):
    #   * if distance > melee_range: move toward player at chase_speed
    #   * else: telegraph -> active window -> damage in arc -> recovery
    #   * recovery is a REAL punish window (recovery timer exposed in snapshot)
    #   * if player retreats for > N seconds, self-exit to REPOSITION


class RangedMode(BossModeBase):
    """Kiting + volley fire. Maintains ``preferred_range`` and fires telegraphed volleys.

    COUNTERS: campers and passive/defensive players who never close the gap.
    BEATEN BY: constant pressure — the wind-up is the gap to close through.
    """

    mode = BossMode.RANGED

    # TODO(build):
    #   * kite to preferred_range; strafe perpendicular when inside the band
    #   * volley: wind-up (muzzle glow) -> N projectiles in a spread -> cooldown
    #   * if player closes to < 0.4 * preferred_range for > 1.5 s, self-exit


class ShieldMode(BossModeBase):
    """Defensive stance with a punishing riposte.

    COUNTERS: rushers — attacking into the shield costs them a counter-hit.
    BEATEN BY: patience — the shield drops after ``shield_hold`` and leaves a
    ``shield_drop_vulnerable`` window where damage is doubled.
    """

    mode = BossMode.SHIELD

    # TODO(build):
    #   * raise shield (incoming dmg * shield_damage_mult)
    #   * if hit while shielded -> open counter_window, riposte toward player
    #   * after shield_hold -> drop -> vulnerable window -> self-exit to REPOSITION
    #   * shield-break rule: if blocked damage in one window > threshold, break early


class SlamMode(BossModeBase):
    """Area denial. Long wind-up ring that expands into the arena, then recovery.

    COUNTERS: cornered / low-mobility players and dodge-spammers (the ring punishes
    panic-rolling by leaving the boss vulnerable through a long recovery).
    BEATEN BY: disciplined spacing — stay outside slam_radius, step in during recovery.
    """

    mode = BossMode.SLAM

    # TODO(build):
    #   * telegraph ring grows over slam_windup (visual + audio tell, mandatory)
    #   * on active frame: single radial damage check within slam_radius + knockback
    #   * recovery, then self-exit (slam has slam_cooldown shared with the boss)
    #   * do NOT enter if slam_cd > 0 — the registry guard rejects it


class RepositionMode(BossModeBase):
    """Neutral transition mode: reset spacing, drop telegraphs, look deliberate.

    WHY: without a neutral beat, mode switching reads as a glitch. This is the mode
    that gives the "adaptive boss is thinking" feeling described in the visuals doc.
    """

    mode = BossMode.REPOSITION

    # TODO(build): drift to a neutral mid-arena point for reposition_time, then done.


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #
class BossModeRegistry:
    """Holds one instance of each mode and validates transitions.

    TODO(build):
        * ``get(mode) -> BossModeBase``
        * ``can_enter(boss, mode) -> tuple[bool, str]`` -> applies cooldowns
          (e.g. slam_cd), rejects unknown modes, and enforces the dwell rule.
        * Keep it a plain dict — no plugin machinery, this is a 4-mode FSM.
    """

    def __init__(self) -> None:
        self._modes: dict[BossMode, BossModeBase] = {}

    def register(self, impl: BossModeBase) -> None:
        raise NotImplementedError

    def get(self, mode: BossMode) -> BossModeBase:
        raise NotImplementedError

    def can_enter(self, boss: "Boss", mode: BossMode) -> tuple[bool, str]:  # noqa: F821
        raise NotImplementedError
