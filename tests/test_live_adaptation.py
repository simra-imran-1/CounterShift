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
from countershift.core.events import EventBus
from countershift.core.rng import Rng
from countershift.play.ai_controller import AIController
from countershift.play.bots import BotFactory
from countershift.play.fight import Fight
from countershift.play.observation import Observation
from countershift.policy.policies import build_policy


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
