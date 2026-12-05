"""Arena + entity rendering: the world layer under the HUD.

WHY THIS EXISTS
    Kept separate from ``hud.py`` because they have different change rates: the arena
    view changes when the *look* changes, the HUD changes when the *AI* changes. Two
    people can work in parallel without conflicts.

SILHOUETTES (mode must be readable without colour)
    CHASE        forward-leaning spiked circle (3 forward spikes)
    RANGED       rotated square/diamond with a visible "barrel" line
    SHIELD       circle with a thick arcs on the player-facing side
    SLAM         heavy, flat-bottomed hexagon + ground ring
    REPOSITION   plain circle, dim
    Interpolate the silhouette during the 0.35 s switch so it morphs rather than pops.

LAYERS (draw order)
    1. floor + faint grid (helps the player judge distance — a real gameplay aid)
    2. boss floor ring (its footprint) + slam telegraph ring
    3. melee telegraph arcs / ranged lane telegraphs
    4. projectiles
    5. entities: player (with dash ghosts), boss (with silhouette + shield arc)
    6. effects (bursts, numbers)
    7. low-hp vignette

STATUS: STUB — design agreed, bodies pending.
"""

from __future__ import annotations

from countershift.core.types import WorldSnapshot


class ArenaView:
    """Draws the arena floor, entities, telegraphs, and projectiles.

    TODO(build):
        * ``draw(surface, snap, fx)``
        * ``_draw_floor``, ``_draw_telegraphs``, ``_draw_player``, ``_draw_boss``,
          ``_draw_projectiles``
        * telegraph easing: use ease-out-quad on radius so it "snaps" at the end —
          that is what makes a wind-up feel dangerous rather than decorative
        * boss facing is visible (a short direction stub) — the player must be able to
          predict the melee arc
    """

    def draw(self, surface, snap: WorldSnapshot, fx=None) -> None:  # noqa: ANN001
        raise NotImplementedError("ArenaView.draw")
