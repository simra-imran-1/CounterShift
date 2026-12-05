"""The visual language: palette, spacing, type scale, timing curves.

WHY THIS EXISTS
    "Visuals and feel" is a real deliverable, not polish. A shape-only game (per the
    proposal) still has to look *intentional*. This file is the style guide as code so
    the arena, HUD, and FX cannot drift apart — and so a teammate can reskin everything
    by editing one file.

DESIGN DIRECTION (v1: "readable arcade")
    * Dark, low-saturation arena so coloured telegraphs are the only bright things.
      Bright = "pay attention", and that must be true for damage warnings.
    * Two hue families only:
          PLAYER  = cyan/teal       (cool, ownable, "you")
          BOSS    = magenta/amber   (hot, threat)
      Style indicators use a third, desaturated set so they never compete with threats.
    * Boss mode is encoded TWICE — colour + silhouette — because colour alone fails for
      colour-blind players and on a projector.
"""

from __future__ import annotations

from dataclasses import dataclass

from countershift.core.types import BossMode, PlayerStyle

Color = tuple[int, int, int]


@dataclass(frozen=True)
class Palette:
    """All colours in one place. RGB, 0-255."""

    # arena
    bg: Color = (14, 16, 22)
    floor: Color = (22, 25, 34)
    floor_grid: Color = (31, 35, 47)
    arena_edge: Color = (56, 62, 80)

    # player
    player: Color = (86, 227, 214)
    player_dash: Color = (150, 250, 240)
    player_hit: Color = (255, 255, 255)

    # boss
    boss: Color = (226, 78, 126)
    boss_vulnerable: Color = (255, 170, 120)
    boss_shielded: Color = (120, 150, 190)

    # threats
    telegraph: Color = (255, 186, 80)
    danger: Color = (255, 74, 74)
    projectile: Color = (255, 138, 92)

    # hud
    text: Color = (226, 232, 240)
    text_dim: Color = (140, 152, 172)
    panel: Color = (18, 21, 29)
    panel_edge: Color = (44, 50, 66)

    # style chips
    style_aggressive: Color = (255, 122, 89)
    style_defensive: Color = (110, 170, 255)
    style_hit_and_run: Color = (190, 140, 255)
    style_unknown: Color = (110, 118, 130)


PALETTE = Palette()

MODE_COLORS: dict[BossMode, Color] = {
    BossMode.CHASE: (240, 140, 60),
    BossMode.RANGED: (160, 120, 240),
    BossMode.SHIELD: (110, 145, 190),
    BossMode.SLAM: (235, 70, 70),
    BossMode.REPOSITION: (120, 126, 140),
}

STYLE_COLORS: dict[PlayerStyle, Color] = {
    PlayerStyle.AGGRESSIVE: (255, 122, 89),
    PlayerStyle.DEFENSIVE: (110, 170, 255),
    PlayerStyle.HIT_AND_RUN: (190, 140, 255),
    PlayerStyle.UNKNOWN: (110, 118, 130),
}


@dataclass(frozen=True)
class Metrics:
    """Layout + type scale. Logical resolution is fixed; everything scales from it."""

    logical_w: int = 960
    logical_h: int = 600
    arena_margin: int = 24
    hud_pad: int = 12
    hud_corner_radius: int = 6
    bar_height: int = 12
    font_body: int = 15
    font_small: int = 12
    font_chip: int = 13
    font_title: int = 22


METRICS = Metrics()


@dataclass(frozen=True)
class Timing:
    """Feel constants (seconds). These are the numbers that make it FEEL good."""

    hitstop: float = 0.045
    screen_shake_hit: float = 0.10
    screen_shake_slam: float = 0.28
    shake_max_px: float = 6.0
    flash_duration: float = 0.08
    telegraph_blink_hz: float = 3.0
    telegraph_min_duration: float = 0.30
    fight_intro: float = 1.10
    death_slowmo: float = 0.70
    chip_fade: float = 0.25
    style_switch_flash: float = 0.40
    mode_switch_pulse: float = 0.35


TIMING = Timing()
