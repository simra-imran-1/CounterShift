"""The mechanics promises from the design docs. Each of these is a "never" in prose.

If one of these fails, the game is lying to the player — and no amount of AI logic
downstream can fix that.
"""

from __future__ import annotations

import pathlib
import re

import pytest

from countershift.combat.boss_modes import default_registry
from countershift.combat.resolution import HitResolver
from countershift.core.config import load_config
from countershift.core.types import BossMode
from countershift.entities.boss import Boss, BossStats
from countershift.entities.intent import Intent
from countershift.entities.player import Player, PlayerStats
from countershift.play.fight import Fight


@pytest.fixture()
def cfg():
    return load_config("base")


def _quiet_fight(cfg, **kw) -> Fight:
    """A fight with no controller so nothing advances on its own."""
    return Fight(cfg, seed=3, **kw)


# --------------------------------------------------------------------------- #
# Telegraph contract
# --------------------------------------------------------------------------- #
def test_slam_never_damages_before_telegraph_completes(cfg):
    """The telegraph contract: damage can only land after the full wind-up."""
    fight = _quiet_fight(cfg)
    fight.boss.force_mode(BossMode.SLAM)
    fight._entered_mode = None
    slam_windup = fight.boss.stats.slam_windup

    hp_before = fight.player.hp
    # stand right on top of the boss, so distance cannot save the player
    fight.player.teleport(fight.boss.pos)
    elapsed = 0.0
    while elapsed < slam_windup - 0.05:
        fight.step(Intent())
        fight.player.teleport(fight.boss.pos)   # keep them inside the ring
        elapsed = fight.clock.now
        assert fight.player.hp == hp_before, f"damage landed at t={elapsed}, before windup"

    # ... and it must land after the wind-up
    for _ in range(120):
        fight.step(Intent())
        fight.player.teleport(fight.boss.pos)
    assert fight.player.hp < hp_before


def test_telegraph_geometry_matches_hit_geometry(cfg):
    """The drawn radius and the damaging radius come from the same value."""
    fight = _quiet_fight(cfg)
    assert fight.boss.stats.slam_radius == cfg.get("boss.slam.radius")
    # hit resolution uses the same number the renderer will draw
    inside = (fight.boss.pos[0] + fight.boss.stats.slam_radius - 1, fight.boss.pos[1])
    outside = (fight.boss.pos[0] + fight.boss.stats.slam_radius + 1, fight.boss.pos[1])
    assert HitResolver.within_radius(fight.boss.pos, fight.boss.stats.slam_radius, inside)
    assert not HitResolver.within_radius(fight.boss.pos, fight.boss.stats.slam_radius, outside)


def test_all_damaging_windups_meet_the_minimum(cfg):
    """Every damaging mode telegraphs at least feel.telegraph_min_duration."""
    minimum = cfg.get("feel.telegraph_min_duration")
    for key in ("boss.chase.windup", "boss.ranged.fire_windup", "boss.slam.windup"):
        assert cfg.get(key) >= minimum, f"{key} is shorter than the readable minimum"


# --------------------------------------------------------------------------- #
# Player defence
# --------------------------------------------------------------------------- #
def test_dodge_iframes_prevent_damage(cfg):
    """Damage during dodge i-frames is fully ignored."""
    stats = PlayerStats.from_config(cfg.section("player"))
    player = Player((100.0, 100.0), _arena(cfg), stats)
    player.update(Intent(move=(1.0, 0.0), dodge_pressed=True), 1 / 60)
    assert player.is_dodging and player.is_invulnerable
    taken = player.apply_damage(50.0, source="test")
    assert taken == 0.0
    assert player.hp == stats.max_hp


def test_attack_cooldown_is_enforced(cfg):
    """Spamming attack cannot exceed 1/attack_cooldown attacks per second."""
    stats = PlayerStats.from_config(cfg.section("player"))
    player = Player((100.0, 100.0), _arena(cfg), stats)
    swings = []
    player.on_attack = lambda facing: swings.append(1)
    dt = 1 / 60
    for _ in range(600):                      # 10 seconds of holding attack
        player.update(Intent(attack_pressed=True), dt)
    expected_max = int(10.0 / stats.attack_cooldown) + 1
    assert 0 < len(swings) <= expected_max


def test_no_module_writes_hp_outside_resolution(cfg):
    """Grep-level guarantee that hp is only mutated in combat resolution paths."""
    root = pathlib.Path(__file__).resolve().parents[1] / "countershift"
    offenders = []
    for path in root.rglob("*.py"):
        if path.name in {"player.py", "boss.py"}:
            continue                          # entities own their own hp via apply_damage
        text = path.read_text(encoding="utf-8")
        if re.search(r"\.hp\s*(=|\+=|-=)\s*[^=]", text):
            offenders.append(str(path.relative_to(root)))
    assert not offenders, f"hp written outside entities: {offenders}"


def _arena(cfg):
    from countershift.core.arena import Arena
    return Arena.from_config(cfg.section("arena"))


# --------------------------------------------------------------------------- #
# Boss defence / reward windows
# --------------------------------------------------------------------------- #
def test_shield_reduces_damage_and_vulnerable_window_doubles_it(cfg):
    stats = BossStats.from_config(cfg.section("boss"))
    boss = Boss((200.0, 200.0), _arena(cfg), stats)

    plain = boss.apply_damage(100.0)
    assert plain == pytest.approx(100.0)

    boss.hp = stats.max_hp
    boss.mode = BossMode.SHIELD
    boss.shield_hp_mult = stats.shield_damage_mult
    shielded = boss.apply_damage(100.0)
    assert shielded == pytest.approx(100.0 * stats.shield_damage_mult)
    assert boss.shield_blocked > 0

    boss.hp = stats.max_hp
    boss.shield_hp_mult = 1.0
    boss.vulnerable_t = 1.0
    vulnerable = boss.apply_damage(10.0)
    assert vulnerable == pytest.approx(20.0)


def test_hp_never_goes_negative(cfg):
    stats = BossStats.from_config(cfg.section("boss"))
    boss = Boss((200.0, 200.0), _arena(cfg), stats)
    taken = boss.apply_damage(stats.max_hp * 10)
    assert taken == pytest.approx(stats.max_hp)
    assert boss.hp == 0.0
    assert not boss.is_alive
    assert boss.apply_damage(10.0) == 0.0     # dead bosses absorb nothing


def test_phase_brackets(cfg):
    stats = BossStats.from_config(cfg.section("boss"))
    boss = Boss((200.0, 200.0), _arena(cfg), stats)
    boss.hp = stats.max_hp
    assert boss.phase == 1
    boss.hp = stats.max_hp * 0.5
    assert boss.phase == 2
    boss.hp = stats.max_hp * 0.1
    assert boss.phase == 3


# --------------------------------------------------------------------------- #
# Mode switching rules (decisions D2 and D5)
# --------------------------------------------------------------------------- #
def test_min_dwell_blocks_instant_switch(cfg):
    fight = _quiet_fight(cfg)
    fight.boss.force_mode(BossMode.CHASE)
    fight.boss.mode_elapsed = 0.0
    assert fight.boss.set_mode(BossMode.RANGED) is False
    fight.boss.mode_elapsed = cfg.get("boss.general.mode_min_dwell") + 0.01
    assert fight.boss.set_mode(BossMode.RANGED) is True


def test_switch_during_telegraph_forces_a_full_fresh_warning(cfg):
    """D5: switching abandons the old tell, but the boss must pay a FULL wind-up
    before it can damage anyone again — the player never loses warning time."""
    fight = _quiet_fight(cfg)
    fight.boss.force_mode(BossMode.CHASE)
    fight.boss.mode_elapsed = 5.0
    fight.boss.start_telegraph(0.85)
    fight.boss.telegraph_t = 0.20            # nearly done

    assert fight.boss.set_mode(BossMode.RANGED) is True
    assert fight.boss.telegraph_t == 0.0     # the old tell is abandoned, not reused
    assert fight.boss.min_next_windup >= fight.boss.stats.telegraph_min

    # the next wind-up cannot be shorter than the readable minimum
    fight.boss.start_telegraph(0.05)         # an impatient mode asking for almost nothing
    assert fight.boss.telegraph_t >= fight.boss.stats.telegraph_min


def test_registry_rejects_slam_on_cooldown(cfg):
    fight = _quiet_fight(cfg)
    fight.boss.force_mode(BossMode.CHASE)
    fight.boss.mode_elapsed = 5.0
    fight.boss.slam_cd = 2.0
    registry = default_registry()
    allowed, reason = registry.can_enter(fight.boss, BossMode.SLAM)
    assert not allowed and "cooldown" in reason


def test_every_mode_is_registered():
    registry = default_registry()
    for mode in BossMode:
        assert registry.get(mode).mode == mode


# --------------------------------------------------------------------------- #
# Fight lifecycle
# --------------------------------------------------------------------------- #
def test_fight_ends_with_an_outcome(cfg):
    fight = _quiet_fight(cfg)
    result = fight.run(max_seconds=20)
    assert fight.is_over
    assert result.duration > 0
    assert result.outcome.value in {"player_win", "boss_win", "draw"}


def test_idle_player_eventually_loses(cfg):
    """A player who never moves should be beaten — the boss must be a threat."""
    fight = _quiet_fight(cfg)
    result = fight.run(max_seconds=60)
    assert result.outcome.value == "boss_win"
    assert result.damage_dealt > 0


def test_boss_takes_damage_when_the_player_swings(cfg):
    fight = _quiet_fight(cfg)
    fight.boss.force_mode(BossMode.REPOSITION)
    fight._entered_mode = None
    fight.player.teleport((fight.boss.pos[0], fight.boss.pos[1] + 40))
    fight.player.facing = (0.0, -1.0)
    hp_before = fight.boss.hp
    for _ in range(30):
        fight.step(Intent(attack_pressed=True, aim=(0.0, -1.0)))
    assert fight.boss.hp < hp_before


def test_intro_beat_precedes_the_fight(cfg):
    """The boss wakes up before it starts chasing (reads as intentional)."""
    fight = _quiet_fight(cfg)
    intro = cfg.get("boss.general.intro_time")
    assert fight.phase.value == "warmup"
    while fight.clock.now < intro - 0.05:
        fight.step(Intent())
        assert fight.phase.value == "warmup"
    for _ in range(5):
        fight.step(Intent())
    assert fight.phase.value == "adapting"
