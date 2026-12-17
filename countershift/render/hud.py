"""On-screen information design — and the demo's whole argument.

WHY THIS EXISTS
    The proposal requires the detected player style and the boss's current mode to be
    visible. That requirement is the project's biggest presentational asset: for most
    games an adaptive boss's reasoning is invisible, so nobody believes it is adapting.
    Here the reasoning is the entertainment.

LAYOUT (logical 960x600)
    A real layout, not floating widgets: the arena is a framed stage in the middle and
    the HUD lives in bands above and below it. The first version drew boxless labels at
    arbitrary coordinates and read as unfinished.

        +----------------------------------------------------------+
        | THE ADAPTIVE ...............................  00:42       |  top band
        | [======== boss hp ========]   ● ● ○      SHIELD           |
        +----------------------------------------------------------+
        |                     the arena                            |
        +----------------------------------------------------------+
        | YOU [====hp====]           SHIELD: wait, then hit         |  bottom band
        |  HP 130   DODGE ready   ATTACK ready    WASD  CLICK  SPACE|  key legend
        +----------------------------------------------------------+

INFORMATION HIERARCHY
    Tier 1 (always, large): boss HP, boss MODE, player HP.
    Tier 2 (always, small): mode hint, cooldown readiness, controls.
    Tier 3 (F1): the raw feature vector and policy internals — arrives with M3/M6.

KEY PRINCIPLE: every AI number shown must be a number the code actually uses. No
decorative meters. The player style chip shows "observing…" until a classifier exists,
which is exactly what D4 specifies.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from countershift.core.types import BossMode, PlayerStyle, WorldSnapshot
from countershift.render.theme import METRICS, MODE_COLORS, PALETTE, STYLE_COLORS

# Bands. The arena view is handed these numbers so the two never disagree.
TOP_BAND_H = 92
BOTTOM_BAND_H = 96
ARENA_X = 20
ARENA_Y = TOP_BAND_H + 4


@dataclass
class HudConfig:
    show_ai_panel: bool = True
    show_debug: bool = False
    show_fps: bool = False
    show_hints: bool = True
    scale: float = 1.0


# What each mode is asking of the player, in plain words. This is the teaching layer:
# a player should not have to reverse-engineer four modes from silhouettes alone.
MODE_HINTS: dict[BossMode, str] = {
    BossMode.CHASE: "it's coming for you — swing as it winds up, then step back",
    BossMode.RANGED: "keep moving sideways — the volley telegraphs a lane",
    BossMode.SHIELD: "DON'T swing — wait for the drop, then it takes double",
    BossMode.SLAM: "get out of the ring, then run back in to punish",
    BossMode.REPOSITION: "free window — close the gap and hit it",
}


def boss_read_sentence(result) -> str:
    """Generate the end-screen sentence from the recorded fight aggregates."""
    mode_counts = result.mode_counts or {}
    style_counts = result.style_counts or {}
    mode = max(mode_counts, key=mode_counts.get) if mode_counts else "chase"
    style = max(style_counts, key=style_counts.get) if style_counts else "unknown"
    return f"I read you as {style.replace('_', ' ')} and spent most of the fight in {mode}."


class Hud:
    """Draws the overlay from a WorldSnapshot plus optional AI state."""

    def __init__(self, size: tuple[int, int], cfg: HudConfig | None = None) -> None:
        self.cfg = cfg or HudConfig()
        self.width, self.height = size
        pygame.font.init()
        # A proper type scale. The first version used 12-22px for everything, which is
        # why nothing on screen had any hierarchy.
        self.font_huge = pygame.font.Font(None, METRICS.font_huge)
        self.font_big = pygame.font.Font(None, METRICS.font_big)
        self.font_title = pygame.font.Font(None, METRICS.font_title)
        self.font_body = pygame.font.Font(None, METRICS.font_body)
        self.font_small = pygame.font.Font(None, METRICS.font_small)
        self.font_tiny = pygame.font.Font(None, METRICS.font_tiny)
        self._mode_changed_at = -10.0
        self._last_mode: BossMode | None = None

    # --- helpers ------------------------------------------------------------
    @staticmethod
    def _band(surface: pygame.Surface, rect: pygame.Rect, fill, edge) -> None:
        """A HUD band with a hairline bottom edge instead of a rounded floating box."""
        pygame.draw.rect(surface, fill, rect)
        pygame.draw.line(surface, edge, (rect.left, rect.bottom - 1), (rect.right, rect.bottom - 1))

    @staticmethod
    def _bar(surface, rect: pygame.Rect, frac: float, color, bg=(42, 48, 64)) -> None:
        frac = max(0.0, min(1.0, frac))
        pygame.draw.rect(surface, bg, rect, border_radius=rect.h // 2)
        inner = pygame.Rect(rect.x, rect.y, int(rect.w * frac), rect.h)
        if inner.w > 0:
            pygame.draw.rect(surface, color, inner, border_radius=rect.h // 2)
            # a lighter top third reads as a highlight and stops bars looking flat
            hi = pygame.Rect(inner.x, inner.y + 1, inner.w, max(1, inner.h // 3))
            if hi.w > 1:
                light = tuple(min(255, c + 42) for c in color)
                pygame.draw.rect(surface, light, hi, border_radius=hi.h // 2)

    def _text(self, surface, text: str, pos, font=None, color=None, anchor="left") -> None:
        font = font or self.font_small
        color = color or PALETTE.text
        surf = font.render(text, True, color)
        rect = surf.get_rect()
        if anchor == "right":
            rect.topright = pos
        elif anchor == "center":
            rect.midtop = pos
        elif anchor == "midleft":
            rect.midleft = pos
        else:
            rect.topleft = pos
        surface.blit(surf, rect)

    # --- main draw ----------------------------------------------------------
    def draw(
        self, surface: pygame.Surface, snap: WorldSnapshot, ai_state: dict | None = None
    ) -> None:
        ai_state = ai_state or {}
        self._ai_style = ai_state.get("style", PlayerStyle.UNKNOWN)
        self._ai_confidence = float(ai_state.get("confidence", 0.0))
        self._draw_top_band(surface, snap, ai_state)
        self._draw_bottom_band(surface, snap, ai_state)
        if self.cfg.show_debug:
            self._draw_debug_panel(surface, ai_state)
        switch_t = ai_state.get("switch_t")
        if switch_t is not None and self.cfg.show_ai_panel and snap.t - float(switch_t) <= 2.0:
            reason = str(ai_state.get("switch_reason", ""))
            text = self._toast_text(reason, snap.boss.mode)
            self.adaptation(surface, text, MODE_COLORS.get(snap.boss.mode, PALETTE.boss))

    @staticmethod
    def _toast_text(reason: str, mode: BossMode) -> str:
        hints = {
            "aggressive": "you keep rushing in",
            "defensive": "you keep holding range",
            "hit_and_run": "you keep striking and retreating",
        }
        style = next((key for key in hints if key in reason.lower()), "your pattern is clear")
        return f"BOSS ADAPTS -> {mode.value.upper()}  ({hints.get(style, style)})"

    def _draw_debug_panel(self, surface: pygame.Surface, ai_state: dict) -> None:
        """Show the live classifier/policy values behind the F1 debug toggle."""
        panel = pygame.Rect(28, ARENA_Y + 18, 330, 112)
        pygame.draw.rect(surface, (18, 22, 32), panel, border_radius=6)
        pygame.draw.rect(surface, PALETTE.panel_edge, panel, width=1, border_radius=6)
        features = ai_state.get("features", {}) or {}
        style = ai_state.get("style", PlayerStyle.UNKNOWN)
        style_value = getattr(style, "value", str(style))
        lines = (
            f"policy: {ai_state.get('policy', 'none')}",
            f"style: {style_value}  confidence: {float(ai_state.get('confidence', 0.0)):.2f}",
            f"distance: {float(features.get('avg_distance', 0.0)):.1f}  "
            f"attacks/s: {float(features.get('attack_rate', 0.0)):.2f}",
            f"decision: {str(ai_state.get('reason', 'observing'))[:38]}",
            f"learner: {self._learner_summary(ai_state.get('learner', {}))}",
        )
        for index, line in enumerate(lines):
            self._text(surface, line, (40, panel.y + 10 + index * 23), self.font_tiny, PALETTE.text)

    @staticmethod
    def _learner_summary(state: dict) -> str:
        table = state.get("table", {}) if isinstance(state, dict) else {}
        return f"{len(table)} rows" if isinstance(table, dict) else "none"

    # --- top: boss ----------------------------------------------------------
    def _draw_top_band(self, surface: pygame.Surface, snap: WorldSnapshot, ai_state: dict) -> None:
        band = pygame.Rect(0, 0, self.width, TOP_BAND_H)
        self._band(surface, band, PALETTE.panel, PALETTE.panel_edge)

        # name + timer
        self._text(surface, "THE ADAPTIVE", (24, 14), self.font_title, PALETTE.text)
        minutes, seconds = int(snap.t) // 60, int(snap.t) % 60
        self._text(
            surface,
            f"{minutes:02d}:{seconds:02d}",
            (self.width - 24, 18),
            self.font_title,
            PALETTE.text_dim,
            anchor="right",
        )

        # hp bar — the widest, brightest thing in the top band
        bar = pygame.Rect(24, 46, 430, 16)
        frac = snap.boss.hp / snap.boss.max_hp
        self._bar(surface, bar, frac, PALETTE.boss)
        self._text(
            surface,
            f"{int(snap.boss.hp)} / {int(snap.boss.max_hp)}",
            (bar.right + 12, bar.y - 1),
            self.font_small,
            PALETTE.text_dim,
            anchor="midleft",
        )

        # phase pips
        phase = 1 if frac > 0.66 else 2 if frac > 0.33 else 3
        for i in range(3):
            x = bar.right + 108 + i * 20
            color = PALETTE.boss if i < phase else (56, 62, 80)
            pygame.draw.circle(surface, color, (x, bar.centery), 7)

        # mode chip, right side of the band — big, colour-coded, colourblind-safe by text
        mode = snap.boss.mode
        color = MODE_COLORS.get(mode, PALETTE.boss)
        label = mode.value.upper()
        sw = self.font_big.size(label)[0] + 34
        rect = pygame.Rect(self.width - 24 - sw, 40, sw, 34)
        pygame.draw.rect(surface, color, rect, border_radius=17)
        self._text(
            surface,
            label,
            (rect.centerx, rect.y + 8),
            self.font_big,
            PALETTE.text_on_color,
            anchor="center",
        )

        if mode is not self._last_mode:
            self._last_mode = mode
            self._mode_changed_at = snap.t

        # plain-language hint, centred under the boss bar: the teaching layer.
        # It must never contradict the big callout, so vulnerability wins.
        if snap.boss.is_vulnerable:
            hint = "NOW — its shield is down and it takes double damage"
        else:
            hint = MODE_HINTS.get(mode, "")
        if hint and self.cfg.show_hints:
            self._text(
                surface, hint, (self.width // 2, 74), self.font_body, PALETTE.text, anchor="center"
            )

    # --- bottom: player -----------------------------------------------------
    def _draw_bottom_band(
        self, surface: pygame.Surface, snap: WorldSnapshot, ai_state: dict
    ) -> None:
        top = self.height - BOTTOM_BAND_H
        band = pygame.Rect(0, top, self.width, BOTTOM_BAND_H)
        self._band(surface, band, PALETTE.panel, PALETTE.panel_edge)

        player = snap.player
        hp_frac = player.hp / player.max_hp

        self._text(surface, "YOU", (24, top + 12), self.font_title, PALETTE.text)
        bar = pygame.Rect(24, top + 42, 260, 16)
        bar_color = PALETTE.player if hp_frac > 0.3 else PALETTE.danger
        self._bar(surface, bar, hp_frac, bar_color)
        self._text(
            surface,
            f"{int(player.hp)}",
            (bar.right + 12, bar.y - 1),
            self.font_body,
            PALETTE.text,
            anchor="midleft",
        )

        # readiness pips: readable state beats a mystery cooldown bar
        atk_cd = player.attack_cd_remaining
        atk_max = 0.30
        x = 330
        for name, remaining, full in (
            ("ATTACK", atk_cd, atk_max),
            ("DODGE", player.dodge_cd_remaining, 1.20),
        ):
            ready = remaining <= 0.0
            chip = pygame.Rect(x, top + 40, 108, 20)
            col = PALETTE.player if ready else (58, 66, 86)
            pygame.draw.rect(surface, col, chip, border_radius=10)
            label_col = (14, 22, 26) if ready else PALETTE.text_faint
            self._text(
                surface,
                name,
                (chip.centerx, chip.y + 4),
                self.font_small,
                label_col,
                anchor="center",
            )
            if not ready and full > 0:
                fill = 1.0 - min(1.0, remaining / full)
                pygame.draw.rect(
                    surface,
                    PALETTE.player_dash,
                    pygame.Rect(chip.x, chip.bottom - 3, int(chip.w * fill), 3),
                )
            x += 118

        # controls, always visible: the single biggest "I couldn't work out how to attack"
        # fix is simply having it on screen
        controls = "WASD move    MOUSE aim    CLICK attack    SPACE dodge    P pause    R restart"
        self._text(
            surface,
            controls,
            (self.width - 24, top + 44),
            self.font_small,
            PALETTE.text_faint,
            anchor="right",
        )

        # AI panel sits in the bottom band, left, where it reads as part of the player's row
        if self.cfg.show_ai_panel:
            self._draw_style_line(surface, top, ai_state)

    def _draw_style_line(self, surface: pygame.Surface, top: int, ai_state: dict) -> None:
        style = ai_state.get("style", PlayerStyle.UNKNOWN)
        if not isinstance(style, PlayerStyle):
            try:
                style = PlayerStyle(style)
            except ValueError:
                style = PlayerStyle.UNKNOWN
        color = STYLE_COLORS.get(style, PALETTE.style_unknown)
        label = (
            "watching how you play…"
            if style == PlayerStyle.UNKNOWN
            else style.value.replace("_", " ").upper()
        )
        if style != PlayerStyle.UNKNOWN:
            label += f"  {self._ai_confidence:.0%}"
        self._text(surface, "STYLE", (24, top + 70), self.font_small, PALETTE.text_faint)
        self._text(surface, label, (88, top + 68), self.font_body, color)

    def watermark(self, surface: pygame.Surface, text: str) -> None:
        """A quiet status note. Deliberately tiny and dim: it is a disclaimer, not a
        feature, and it should never compete with the mode hint above it."""
        surf = self.font_tiny.render(text, True, PALETTE.text_faint)
        surface.blit(surf, (self.width - 24 - surf.get_width(), self.height - 18))

    # --- banners ------------------------------------------------------------
    def banner(self, surface: pygame.Surface, text: str, color, sub: str = "") -> None:
        """A big centred callout for the one thing the player must notice right now."""
        surf = self.font_huge.render(text, True, color)
        rect = surf.get_rect(midtop=(self.width // 2, ARENA_Y + 26))
        shadow = self.font_huge.render(text, True, (8, 9, 13))
        surface.blit(shadow, rect.move(2, 2))
        surface.blit(surf, rect)
        if sub:
            s = self.font_body.render(sub, True, PALETTE.text)
            r = s.get_rect(midtop=(self.width // 2, rect.bottom + 4))
            sh = self.font_body.render(sub, True, (8, 9, 13))
            surface.blit(sh, r.move(1, 1))
            surface.blit(s, r)

    def adaptation(self, surface: pygame.Surface, text: str, color) -> None:
        """Draw the adaptation notice in its own strip above combat prompts."""
        top = ARENA_Y + 2
        height = 24
        strip = pygame.Rect(0, top, self.width, height)
        pygame.draw.rect(surface, PALETTE.panel, strip)
        pygame.draw.line(
            surface, color, (strip.left, strip.bottom - 1), (strip.right, strip.bottom - 1)
        )
        self._text(
            surface, text, (self.width // 2, top + 2), self.font_small, color, anchor="center"
        )

    # --- end screen ---------------------------------------------------------
    def draw_end(self, surface: pygame.Surface, result, message: str = "") -> None:
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((8, 9, 13, 205))
        surface.blit(overlay, (0, 0))

        won = result.outcome.value == "player_win"
        title = "YOU WIN" if won else "YOU DIED"
        color = PALETTE.player if won else PALETTE.boss
        self._text(
            surface,
            title,
            (self.width // 2, self.height // 2 - 110),
            self.font_huge,
            color,
            anchor="center",
        )

        lines = [
            f"{result.duration:.1f}s   ·   you dealt {int(result.damage_taken)}"
            f"   ·   you took {int(result.damage_dealt)}",
            f"{result.switches} mode switches",
            boss_read_sentence(result),
        ]
        for i, line in enumerate(lines):
            self._text(
                surface,
                line,
                (self.width // 2, self.height // 2 - 34 + i * 24),
                self.font_body,
                PALETTE.text_dim,
                anchor="center",
            )

        if message:
            self._text(
                surface,
                message,
                (self.width // 2, self.height // 2 + 34),
                self.font_body,
                PALETTE.text,
                anchor="center",
            )
