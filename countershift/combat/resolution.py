"""Hit detection, damage application, and the fight outcome check.

WHY THIS EXISTS
    One place where "did it hit?" and "how much landed?" are answered, so that:
      * shields / i-frames / dodge are honoured consistently,
      * every point of damage produces exactly one event (the reward signal and the
        telemetry both depend on there being no double-counting),
      * the boss's ``apply_damage`` return value is the honest "damage dealt minus
        damage taken" quantity the Q-learning reward is built from.

RULE: no other module writes to ``.hp``. Ever.

STATUS: STUB — interface agreed, bodies pending.
"""

from __future__ import annotations

from countershift.core.types import Vec2, WorldSnapshot


class HitResolver:
    """Resolves all damage exchange for one tick.

    TODO(build):
        * ``melee_arc(origin, facing, range, arc_deg, target_pos, target_r) -> bool``
        * ``circle(center, radius, target_pos, target_r) -> bool``
        * ``resolve_player_attack(world, player, boss, bus) -> float``
          (respects boss shield -> shield_block event)
        * ``resolve_boss_attacks(world, boss, player, projectiles, bus) -> float``
          (respects player iframes -> dodge is rewarded implicitly)
        * ``check_outcome(player, boss, t) -> Outcome | None`` with draw/timeout rules
    """

    @staticmethod
    def circle_overlap(a: Vec2, ar: float, b: Vec2, br: float) -> bool:
        raise NotImplementedError

    @staticmethod
    def melee_arc(origin: Vec2, facing: Vec2, reach: float, arc_deg: float,
                  target_pos: Vec2, target_r: float) -> bool:
        """True when the target is inside the reach and inside the arc half-angle.

        TODO(build): distance test, then angle between facing and (target-origin).
        """
        raise NotImplementedError
