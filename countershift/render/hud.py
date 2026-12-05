"""On-screen information design — and the demo's whole argument.

WHY THIS EXISTS
    The proposal requires the detected player style and the boss's current mode to be
    visible. That requirement is the project's biggest presentational asset: for most
    games an adaptive boss's reasoning is invisible, so nobody believes it is adapting.
    Here the reasoning is the entertainment.

LAYOUT (logical 960x600)
    top     : boss name + phase pips + HP bar, fight timer
    above boss: its current mode
    bottom  : player HP + dodge/attack readiness
    left    : AI panel — style chip, confidence, the handful of numbers driving it

INFORMATION HIERARCHY
    Tier 1 (always, large): boss HP, boss MODE, player HP, player style.
    Tier 2 (always, small): confidence, distance, attack rate, dodge cooldown.
    Tier 3 (F1): the raw feature vector and policy internals — arrives with M3/M6.

KEY PRINCIPLE: every AI number shown must be a number the code actually uses. No
decorative meters. Anything on screen should be inspectable.

At this milestone the game has no classifier yet, so the style chip shows
"observing…" — which is exactly what D4 says it should look like during warm-up.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from countershift.core.types import BossMode, PlayerStyle, WorldSnapshot
from countershift.render.theme import (
    MODE_COLORS,
    PALETTE,
    STYLE_COLORS,
    TIMING,
)


@dataclass
class HudConfig:
    show_ai_panel: bool = True
    show_debug: bool = False
    show_fps: bool = False
    scale: float = 1.0


class Hud:
    """Draws the overlay from a WorldSnapshot plus optional AI state."""

    def __init__(self, size: tuple[int, int], cfg: HudConfig | None = None) -> None:
        self.cfg = cfg or HudConfig()
        self.width, self.height = size
        pygame.font.init()
        self.font_body = pygame.font.Font(None, 22)
        self.font_small = pygame.font.Font(None, 18)
        self.font_chip = pygame.font.Font(None, 20)
        self.font_title = pygame.font.Font(None, 30)
        self._mode_changed_at = -10.0
        self._last_mode: BossMode | None = None

    # --- helpers ------------------------------------------------------------
    def _panel(self, rect: pygame.Rect) -> None:
        surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        surf.fill((*PALETTE.panel, 225))
        pygame.draw.rect(surf, (*PALETTE.panel_edge, 255), surf.get_rect(), 1,
                         border_radius=6)
        pygame.draw.rect(surf, (*PALETTE.panel_edge, 90), surf.get_rect(), 1,
                         border_radius=6)

    @staticmethod
    def _bar(surface, rect: pygame.Rect, frac: float, color, bg=(38, 42, 54)) -> None:
        frac = max(0.0, min(1.0, frac))
        pygame.draw.rect(surface, bg, rect, border_radius=3)
        inner = pygame.Rect(rect.x, rect.y, int(rect.w * frac), rect.h)
        if inner.w > 0:
            pygame.draw.rect(surface, color, inner, border_radius=3)
        pygame.draw.rect(surface, PALETTE.panel_edge, rect, 1, border_radius=3)

    def _text(self, surface, text: str, pos, font=None, color=None, anchor="left") -> None:
        font = font or self.font_small
        color = color or PALETTE.text
        surf = font.render(text, True, color)
        rect = surf.get_rect()
        if anchor == "right":
            rect.topright = pos
        elif anchor == "center":
            rect.midtop = pos
        else:
            rect.topleft = pos
        surface.blit(surf, rect)

    # --- main draw ----------------------------------------------------------
    def draw(self, surface: pygame.Surface, snap: WorldSnapshot,
             ai_state: dict | None = None) -> None:
        ai_state = ai_state or {}
        self._draw_boss_header(surface, snap)
        self._draw_mode_chip(surface, snap)
        self._draw_player_panel(surface, snap)
        if self.cfg.show_ai_panel:
            self._draw_ai_panel(surface, snap, ai_state)

    # --- boss ---------------------------------------------------------------
    def _draw_boss_header(self, surface: pygame.Surface, snap: WorldSnapshot) -> None:
        name = "THE ADAPTIVE"
        self._text(surface, name, (28, 20), self.font_title, PALETTE.text)

        bar = pygame.Rect(28, 54, 380, 14)
        self._bar(surface, bar, snap.boss.hp / snap.boss.max_hp, PALETTE.boss)

        # phase pips (1/2/3) — matches Boss.phase and the Q-learning bracket
        frac = snap.boss.hp / snap.boss.max_hp
        phase = 1 if frac > 0.66 else 2 if frac > 0.33 else 3
        for i in range(3):
            x = bar.right + 12 + i * 18
            color = PALETTE.boss if i < phase else (48, 52, 64)
            pygame.draw.circle(surface, color, (x, bar.centery), 6)

        # fight timer
        minutes = int(snap.t) // 60
        seconds = int(snap.t) % 60
        self._text(surface, f"{minutes:02d}:{seconds:02d}", (self.width - 28, 22),
                   self.font_title, PALETTE.text_dim, anchor="right")

        hp_text = f"{int(snap.boss.hp)} / {int(snap.boss.max_hp)}"
        self._text(surface, hp_text, (bar.right, bar.bottom + 4), self.font_small,
                   PALETTE.text_dim, anchor="right")

    def _draw_mode_chip(self, surface: pygame.Surface, snap: WorldSnapshot) -> None:
        mode = snap.boss.mode
        color = MODE_COLORS.get(mode, PALETTE.boss)
        label = f"{mode.value.upper()}"
        sw = self.font_chip.size(label)[0] + 24
        rect = pygame.Rect(self.width // 2 - sw // 2, 66, sw, 26)
        pygame.draw.rect(surface, (*color, ), rect, border_radius=13)
        pygame.draw.rect(surface, (20, 22, 30), rect, 2, border_radius=13)
        self._text(surface, label, (rect.centerx, rect.y + 6), self.font_chip,
                   (22, 24, 32), anchor="center")

        if mode != self._last_mode:
            self._last_mode = mode
            self._mode_changed_at = snap.t

        # dwell ring: shows how long this mode has been active (D2 legibility)
        dwell = min(1.0, snap.boss.mode_elapsed / 3.0)
        pygame.draw.arc(surface, color,
                        pygame.Rect(rect.right + 8, rect.y + 3, 20, 20),
                        -1.57, -1.57 + dwell * 6.283, 3)

    # --- player -------------------------------------------------------------
    def _draw_player_panel(self, surface: pygame.Surface, snap: WorldSnapshot) -> None:
        bar = pygame.Rect(28, self.height - 54, 300, 16)
        self._bar(surface, bar, snap.player.hp / snap.player.max_hp, PALETTE.player)
        self._text(surface, f"{int(snap.player.hp)}", (bar.right + 10, bar.y - 2),
                   self.font_body, PALETTE.text)

        # cooldown chips
        dodge_frac = 1.0 - min(1.0, snap.player.dodge_cd_remaining / 1.2)
        chip = pygame.Rect(28, self.height - 28, 120, 12)
        pygame.draw.rect(surface, (34, 38, 50), chip, border_radius=6)
        ready = pygame.Rect(chip.x, chip.y, int(chip.w * dodge_frac), chip.h)
        if ready.w:
            pygame.draw.rect(surface, PALETTE.player_dash if dodge_frac >= 1.0
                             else (90, 120, 130), ready, border_radius=6)
        self._text(surface, "DODGE", (chip.right + 8, chip.y - 1), self.font_small,
                   PALETTE.text_dim)

        atk_ready = snap.player.attack_cd_remaining <= 0
        self._text(surface, "ATTACK" if atk_ready else "…",
                   (chip.right + 74, chip.y - 1), self.font_small,
                   PALETTE.text_dim if atk_ready else (90, 96, 110))

    # --- AI panel -----------------------------------------------------------
    def _draw_ai_panel(self, surface: pygame.Surface, snap: WorldSnapshot,
                       ai_state: dict) -> None:
        rect = pygame.Rect(28, 120, 250, 132)
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill((*PALETTE.panel, 205))
        pygame.draw.rect(panel, (*PALETTE.panel_edge, 255), panel.get_rect(), 1,
                         border_radius=6)
        surface.blit(panel, rect.topleft)

        style: PlayerStyle = ai_state.get("style", PlayerStyle.UNKNOWN)
        confidence: float = float(ai_state.get("confidence", 0.0))
        color = STYLE_COLORS.get(style, PALETTE.style_unknown)

        self._text(surface, "PLAYER STYLE", (rect.x + 12, rect.y + 10),
                   self.font_small, PALETTE.text_dim)

        # D4: during warm-up the chip says "observing…", never "UNKNOWN"
        label = "observing…" if style is PlayerStyle.UNKNOWN else style.value.replace(
            "_", " ").upper()
        self._text(surface, label, (rect.x + 12, rect.y + 30), self.font_body, color)

        if style is not PlayerStyle.UNKNOWN:
            conf_bar = pygame.Rect(rect.x + 12, rect.y + 54, rect.w - 24, 6)
            self._bar(surface, conf_bar, confidence, color)

        # the handful of numbers the AI actually consumes (Tier 2)
        dist = ((snap.boss.pos[0] - snap.player.pos[0]) ** 2 +
                (snap.boss.pos[1] - snap.player.pos[1]) ** 2) ** 0.5
        speed = (snap.player.vel[0] ** 2 + snap.player.vel[1] ** 2) ** 0.5
        rows = [
            f"distance   {dist:5.0f} px",
            f"speed      {speed:5.0f} px/s",
            f"boss hp    {snap.boss.hp / snap.boss.max_hp * 100:5.0f} %",
        ]
        for i, row in enumerate(rows):
            self._text(surface, row, (rect.x + 12, rect.y + 68 + i * 16),
                       self.font_small, PALETTE.text_dim)

        self._text(surface, "AI arrives at M3–M6", (rect.x + 12, rect.bottom - 16),
                   self.font_small, (86, 92, 106))

    # --- end screen ---------------------------------------------------------
    def draw_end(self, surface: pygame.Surface, result, message: str = "") -> None:
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((8, 9, 13, 190))
        surface.blit(overlay, (0, 0))

        won = result.outcome.value == "player_win"
        title = "YOU WIN" if won else "YOU DIED"
        color = PALETTE.player if won else PALETTE.boss
        self._text(surface, title, (self.width // 2, self.height // 2 - 70),
                   self.font_title, color, anchor="center")

        lines = [
            f"{result.duration:.1f} s   ·   {int(result.damage_taken)} damage dealt   "
            f"·   {int(result.damage_dealt)} taken",
            f"{result.switches} mode switches",
        ]
        for i, line in enumerate(lines):
            self._text(surface, line, (self.width // 2, self.height // 2 - 24 + i * 22),
                       self.font_small, PALETTE.text_dim, anchor="center")

        if message:
            self._text(surface, message, (self.width // 2, self.height // 2 + 34),
                       self.font_small, PALETTE.text_dim, anchor="center")
