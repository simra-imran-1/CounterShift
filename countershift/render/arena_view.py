"""Arena + entity rendering: the world layer under the HUD.

WHY THIS EXISTS
    Kept separate from ``hud.py`` because they change at different rates: the arena view
    changes when the *look* changes, the HUD changes when the *AI* changes.

SILHOUETTES (mode must be readable without colour)
    CHASE        forward-spiked circle
    RANGED       diamond with a forward barrel
    SHIELD       circle with a heavy front arc
    SLAM         flat-bottomed hexagon + ground ring
    REPOSITION   plain dim circle

TELEGRAPHS
    Drawn from the SAME numbers the hit test uses (``HitResolver``), so "it looked like
    it should have missed" can never be a bug report. Growth uses ease-out so the tell
    snaps to full size at the moment it fires — that is what makes a wind-up feel
    dangerous instead of decorative.
"""

from __future__ import annotations

import math

import pygame

from countershift.core.arena import Arena
from countershift.core.types import BossMode, WorldSnapshot
from countershift.render.theme import MODE_COLORS, PALETTE, TIMING
from countershift.utils.geometry import deg_to_rad, ease_out_quad


class ArenaView:
    """Draws the floor, telegraphs, entities and projectiles."""

    def __init__(self, arena: Arena, scale: float = 1.0, offset: tuple[float, float] = (0, 0)):
        self.arena = arena
        self.scale = scale
        self.offset = offset

    # --- coordinate helper --------------------------------------------------
    def _p(self, pos) -> tuple[float, float]:
        return (self.offset[0] + pos[0] * self.scale, self.offset[1] + pos[1] * self.scale)

    def _r(self, radius: float) -> float:
        return radius * self.scale

    # --- top level ----------------------------------------------------------
    def draw(
        self,
        surface: pygame.Surface,
        snap: WorldSnapshot,
        fx=None,
        boss_stats=None,
        player_stats=None,
    ) -> None:
        self._draw_floor(surface)
        self._draw_telegraphs(surface, snap, boss_stats)
        self._draw_projectiles(surface, snap)
        self._draw_player(surface, snap, player_stats)
        self._draw_boss(surface, snap, boss_stats)
        self._draw_dodge_window(surface, snap, player_stats)
        if fx is not None:
            fx.draw(surface, snap.t)

    # --- floor --------------------------------------------------------------
    def _draw_floor(self, surface: pygame.Surface) -> None:
        """A lit stage rather than a flat grid.

        Three cheap tricks do most of the work and all of them are draw-order only:
        a vertical gradient so the floor has depth, brighter major grid lines every
        fourth cell so the eye can judge distance, and an inset border glow so the play
        space looks *built* instead of being the colour the rectangles happen to be.
        """
        rect = pygame.Rect(
            self.offset[0],
            self.offset[1],
            self.arena.width * self.scale,
            self.arena.height * self.scale,
        )

        # depth gradient: darker at the top edge, lifting toward the viewer
        bands = 24
        for i in range(bands):
            f = i / (bands - 1)
            band = pygame.Rect(rect.left, rect.top + rect.h * i / bands, rect.w, rect.h / bands + 1)
            col = tuple(int(PALETTE.floor[j] * (0.78 + 0.30 * f)) for j in range(3))
            pygame.draw.rect(surface, col, band)

        # grid, with every 4th line brighter so distances are readable at a glance
        cell = max(32.0, 64.0 * self.scale)
        major = 4
        i = 0
        x = rect.left
        while x < rect.right:
            col = PALETTE.floor_grid_major if i % major == 0 else PALETTE.floor_grid
            pygame.draw.line(surface, col, (x, rect.top), (x, rect.bottom))
            x += cell
            i += 1
        i = 0
        y = rect.top
        while y < rect.bottom:
            col = PALETTE.floor_grid_major if i % major == 0 else PALETTE.floor_grid
            pygame.draw.line(surface, col, (rect.left, y), (rect.right, y))
            y += cell
            i += 1

        # soft inner glow on the arena border: two passes, wide and faint then narrow
        glow = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(glow, (*PALETTE.arena_glow, 60), rect.inflate(6, 6), 6, border_radius=8)
        pygame.draw.rect(glow, (*PALETTE.arena_edge, 235), rect, 2, border_radius=4)
        surface.blit(glow, (0, 0))

    # --- telegraphs ---------------------------------------------------------
    def _draw_telegraphs(self, surface: pygame.Surface, snap: WorldSnapshot, boss_stats) -> None:
        boss = snap.boss
        if not boss.telegraph_active or boss_stats is None:
            return

        # progress comes from the boss itself, so the ring fills exactly in step with
        # the wind-up that will actually deal damage
        frac = min(1.0, max(0.0, boss.telegraph_fraction))
        eased = ease_out_quad(frac)
        pulse = 1.0 + 0.04 * math.sin(snap.t * TIMING.telegraph_blink_hz * math.tau)

        if boss.mode == BossMode.SLAM:
            self._telegraph_ring(surface, snap, boss_stats, eased, pulse)
        elif boss.mode == BossMode.CHASE:
            self._telegraph_arc(surface, snap, boss_stats, eased)
        elif boss.mode == BossMode.RANGED:
            self._telegraph_lane(surface, snap, eased)

    def _draw_dodge_window(
        self, surface: pygame.Surface, snap: WorldSnapshot, player_stats=None
    ) -> None:
        """Show the i-frame window on screen.

        Measured behaviour: a dodge pressed inside the last 0.18s before impact avoids
        the hit completely; pressed any earlier it does nothing at all. That is a very
        narrow, invisible target - so draw it. During the dodge window the player is
        ringed in white: "press SPACE now". Everywhere else they are not.

        This is not a difficulty reduction. It is making an existing rule legible.
        """
        boss = snap.boss
        if not boss.telegraph_active:
            return
        if boss.telegraph_fraction < 0.80:  # roughly the final i-frame span
            return
        pos = self._p(snap.player.pos)
        radius = self._r(player_stats.radius if player_stats else 14) * 2.2
        glow = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        beat = 0.6 + 0.4 * math.sin(snap.t * 40.0)
        pygame.draw.circle(glow, (255, 255, 255, int(70 * beat)), pos, int(radius))
        pygame.draw.circle(glow, (255, 255, 255, 235), pos, int(radius), 3)
        surface.blit(glow, (0, 0))

    def _telegraph_ring(
        self, surface, snap: WorldSnapshot, boss_stats, eased: float, pulse: float
    ) -> None:
        center = self._p(snap.boss.pos)
        full = self._r(boss_stats.slam_radius)
        radius = max(2.0, full * eased * pulse)
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.circle(overlay, (*PALETTE.telegraph, 26), center, int(radius))
        pygame.draw.circle(overlay, (*PALETTE.telegraph, 200), center, int(radius), 3)
        # inner danger core grows with the tell: readable urgency
        pygame.draw.circle(
            overlay, (*PALETTE.danger, int(40 + 60 * eased)), center, int(radius * 0.55)
        )
        surface.blit(overlay, (0, 0))

    def _telegraph_arc(self, surface, snap: WorldSnapshot, boss_stats, eased: float) -> None:
        center = self._p(snap.boss.pos)
        reach = self._r(boss_stats.melee_range) * (0.4 + 0.6 * eased)
        # Chase halts during wind-up; use the latched attack facing so the tell
        # and HitResolver's melee arc describe the same cone.
        # Older/reduced snapshots do not carry facing; keep the tell renderable
        # with a safe deterministic fallback.
        facing = getattr(snap.boss, "facing", (0.0, 1.0))
        if abs(facing[0]) + abs(facing[1]) < 1e-6:
            facing = (0.0, 1.0)
        base_angle = math.atan2(facing[1], facing[0])
        half = deg_to_rad(boss_stats.melee_arc_deg) * 0.5

        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        steps = 14
        points = [center]
        for i in range(steps + 1):
            a = base_angle - half + (2 * half) * (i / steps)
            points.append((center[0] + math.cos(a) * reach, center[1] + math.sin(a) * reach))
        pygame.draw.polygon(overlay, (*PALETTE.telegraph, 60), points)
        pygame.draw.lines(overlay, (*PALETTE.telegraph, 220), False, points[1:], 3)
        surface.blit(overlay, (0, 0))

    def _telegraph_lane(self, surface, snap: WorldSnapshot, eased: float) -> None:
        center = self._p(snap.boss.pos)
        player = self._p(snap.player.pos)
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        width = int(max(2, 10 * eased))
        pygame.draw.line(overlay, (*PALETTE.telegraph, 120), center, player, width)
        surface.blit(overlay, (0, 0))

    # --- projectiles --------------------------------------------------------
    def _draw_projectiles(self, surface: pygame.Surface, snap: WorldSnapshot) -> None:
        for proj in snap.projectiles:
            pos = self._p(proj.pos)
            radius = max(2.0, self._r(proj.radius))
            pygame.draw.circle(surface, PALETTE.projectile, pos, int(radius))
            pygame.draw.circle(surface, (255, 220, 190), pos, max(1, int(radius * 0.45)))

    # --- player -------------------------------------------------------------
    def _draw_player(self, surface: pygame.Surface, snap: WorldSnapshot, player_stats) -> None:
        pos = self._p(snap.player.pos)
        radius = self._r(player_stats.radius if player_stats else 14)

        if snap.player.is_dodging:
            pygame.draw.circle(surface, (*PALETTE.player_dash,), pos, int(radius * 1.5), 2)

        # aim stub: the player must be able to read their own facing
        facing = snap.player.facing
        tip = (pos[0] + facing[0] * radius * 1.9, pos[1] + facing[1] * radius * 1.9)
        pygame.draw.line(surface, PALETTE.player_dash, pos, tip, 3)

        pygame.draw.circle(surface, PALETTE.player, pos, int(radius))
        pygame.draw.circle(surface, (18, 40, 44), pos, int(radius * 0.9), 1)

    # --- boss ---------------------------------------------------------------
    def _draw_boss(self, surface: pygame.Surface, snap: WorldSnapshot, boss_stats) -> None:
        pos = self._p(snap.boss.pos)
        radius = self._r(boss_stats.radius if boss_stats else 34)
        mode = snap.boss.mode
        color = MODE_COLORS.get(mode, PALETTE.boss)

        if snap.boss.is_vulnerable:
            pulse = 0.5 + 0.5 * math.sin(snap.t * 10.0)
            glow = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            pygame.draw.circle(
                glow, (*PALETTE.boss_vulnerable, int(60 + 60 * pulse)), pos, int(radius * 1.9)
            )
            surface.blit(glow, (0, 0))
            color = PALETTE.boss_vulnerable

        self._draw_silhouette(surface, pos, radius, mode, color)

        if snap.boss.mode == BossMode.SHIELD:
            shield = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            backward = math.atan2(snap.boss.vel[1], snap.boss.vel[0]) + math.pi
            pygame.draw.arc(
                shield,
                (*PALETTE.boss_shielded, 220),
                pygame.Rect(
                    pos[0] - radius * 1.25, pos[1] - radius * 1.25, radius * 2.5, radius * 2.5
                ),
                backward - 1.1,
                backward + 1.1,
                6,
            )
            surface.blit(shield, (0, 0))

    def _draw_silhouette(self, surface, pos, radius, mode: BossMode, color) -> None:
        if mode == BossMode.RANGED:
            points = [
                (pos[0], pos[1] - radius),
                (pos[0] + radius, pos[1]),
                (pos[0], pos[1] + radius),
                (pos[0] - radius, pos[1]),
            ]
            pygame.draw.polygon(surface, color, points)
            pygame.draw.polygon(surface, (20, 22, 30), points, 2)
        elif mode == BossMode.SLAM:
            points = []
            for i in range(6):
                a = math.pi / 6 + i * math.pi / 3
                points.append((pos[0] + math.cos(a) * radius, pos[1] + math.sin(a) * radius * 0.92))
            pygame.draw.polygon(surface, color, points)
            pygame.draw.polygon(surface, (30, 16, 16), points, 3)
        else:
            pygame.draw.circle(surface, color, pos, int(radius))
            pygame.draw.circle(surface, (24, 18, 24), pos, int(radius), 2)
            if mode == BossMode.CHASE:
                for i in (-1, 0, 1):
                    tip = (pos[0] + i * radius * 0.45, pos[1] - radius * 1.25)
                    pygame.draw.polygon(
                        surface,
                        color,
                        [
                            (pos[0] + i * radius * 0.45 - 5, pos[1] - radius * 0.7),
                            (pos[0] + i * radius * 0.45 + 5, pos[1] - radius * 0.7),
                            tip,
                        ],
                    )
