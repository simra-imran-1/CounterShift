"""The playable game's own path: detect the player's style, then counter it.

The headless evaluation uses session="bot"; the pygame app uses session="human", which
applies extra live-play rules. These tests cover the second path.
"""

from __future__ import annotations

import os
from collections import Counter

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from countershift.core.config import load_config
from countershift.core.events import EventBus, EventKind
from countershift.core.rng import Rng
from countershift.core.types import PlayerStyle
from countershift.entities.intent import Intent
from countershift.modeling.style_classifier import ClassifierFactory
from countershift.play.ai_controller import AIController
from countershift.play.bots import BotFactory
from countershift.play.fight import Fight
from countershift.play.observation import Observation
from countershift.policy.policies import build_policy
from countershift.telemetry.features import FEATURE_NAMES, FeatureVector


@pytest.mark.parametrize(
    ("bot", "style", "counter"),
    [
        ("rusher", "aggressive", "shield"),
        ("camper", "defensive", "ranged"),
        ("kiter", "hit_and_run", "chase"),
    ],
)
def test_live_game_detects_style_and_counters_it(bot, style, counter):
    cfg = load_config("base").with_difficulty("medium")
    player = BotFactory.build(bot, Rng(3, "live"), cfg)
    fight = Fight(cfg, bus=EventBus(), player_controller=player, player_kind=bot, seed=3)
    observation = Observation(cfg, bus=fight.bus, session="human")
    observation.attach(fight)
    fight.attach_ai(AIController(fight, build_policy("rule_based", cfg), observation, cfg))
    styles, modes = Counter(), Counter()
    while not fight.is_over and fight.clock.now < 45:
        fight.step()
        if fight.clock.now > 8:
            styles[observation.style.value] += 1
            modes[fight.boss.mode.value] += 1
    # A kiter that has not swung for a whole window can briefly read as defensive.
    assert styles[style] / styles.total() > 0.6, styles
    assert modes[counter] / modes.total() > 0.35, modes


def test_debug_toggle_and_restart_keep_the_learned_table(tmp_path):
    pytest.importorskip("pygame")
    from countershift.render.app import App

    path = tmp_path / "q.json"
    cfg = load_config("base").with_overrides({"policy.qlearning.persist": str(path)})
    app = App(cfg, policy="q_learning", record=False, fresh=True)
    learned = app.ai_controller.policy
    key = next(iter(learned.table.values))
    learned.table.values[key] = 7.5
    learned.save(str(path))

    app._set_brain(True)
    app._set_brain(False)
    assert app.ai_controller.policy.table.values[key] == 7.5
    app._restart()
    assert app.ai_controller.policy.table.values[key] == 7.5


def test_aggressive_player_is_slammed_between_shields():
    cfg = load_config("base").with_difficulty("medium")
    player = BotFactory.build("rusher", Rng(3, "live"), cfg)
    bus = EventBus()
    switches, slams = [], []

    def record(event):
        if event.kind == EventKind.MODE_SWITCH:
            switches.append((event.t, event.data["to"]))
        elif event.data.get("attack") == "slam":
            slams.append(event.t)

    bus.subscribe(None, record)
    fight = Fight(cfg, bus=bus, player_controller=player, player_kind="rusher", seed=3)
    observation = Observation(cfg, bus=bus, session="human")
    observation.attach(fight)
    fight.attach_ai(AIController(fight, build_policy("rule_based", cfg), observation, cfg))
    while not fight.is_over and fight.clock.now < 45:
        fight.step()
    started = [t for t, mode in switches if mode == "slam" and t < 43]
    assert len(started) >= 3
    assert len([t for t in slams if t < 45]) >= len(started), "a slam was cancelled"
    # The player always gets the full warning before the slam lands.
    windup = float(cfg.get("boss.slam.windup"))
    assert all(min(s - t for s in slams if s > t) >= windup - 0.05 for t in started)
    counters = [mode for _, mode in switches if mode in ("shield", "slam")]
    assert "slam" in counters and "shield" in counters
    assert ("slam", "slam") not in set(zip(counters, counters[1:], strict=False))


class _FarSpammer:
    """Keeps its distance, strafes, and swings constantly without reaching the boss."""

    def poll(self, dt, world):
        dx = world.boss.pos[0] - world.player.pos[0]
        dy = world.boss.pos[1] - world.player.pos[1]
        distance = max((dx * dx + dy * dy) ** 0.5, 1e-6)
        aim = (dx / distance, dy / distance)
        side = 1.0 if int(world.t / 1.5) % 2 else -1.0
        away = 1.0 if distance < 230 else -0.6 if distance > 320 else 0.0
        move = (-aim[0] * away - aim[1] * side, -aim[1] * away + aim[0] * side)
        size = max((move[0] ** 2 + move[1] ** 2) ** 0.5, 1.0)
        return Intent((move[0] / size, move[1] / size), aim, True, False)


def test_swinging_from_range_without_hitting_is_defensive():
    cfg = load_config("base").with_difficulty("medium")
    fight = Fight(cfg, bus=EventBus(), player_controller=_FarSpammer(), seed=1)
    observation = Observation(cfg, bus=fight.bus, session="human")
    observation.attach(fight)
    fight.attach_ai(AIController(fight, build_policy("rule_based", cfg), observation, cfg))
    styles = Counter()
    while not fight.is_over and fight.clock.now < 45:
        fight.step()
        if fight.clock.now > 10:
            styles[observation.style.value] += 1
    assert styles["defensive"] / styles.total() > 0.9, styles


@pytest.mark.parametrize(
    ("hit_ratio", "engage", "approach", "style"),
    [
        (0.0, 0.0, 0.4, PlayerStyle.DEFENSIVE),  # weaving at range, never connecting
        (0.0, 0.3, 0.4, PlayerStyle.HIT_AND_RUN),  # really steps in, but misses
        (0.6, 0.3, 0.4, PlayerStyle.HIT_AND_RUN),  # steps in and connects
    ],
)
def test_contact_separates_far_swings_from_hit_and_run(hit_ratio, engage, approach, style):
    classifier = ClassifierFactory.build("auto", load_config("base"))
    classifier.manual_mode = True
    values = {name: 0.0 for name in FEATURE_NAMES}
    values.update(
        avg_distance=220.0,
        attack_rate=1.2,
        approach_frac=approach,
        retreat_frac=0.5,
        engage_frac=engage,
        retreat_after_attack=0.6,
        attack_hit_ratio=hit_ratio,
    )
    assert classifier.predict(FeatureVector(values, 0.0, 6.0, 120)).style == style
