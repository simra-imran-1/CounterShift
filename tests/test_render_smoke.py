"""The render layer must at least build, tick and draw without exploding.

Uses SDL's dummy video driver, so this runs on a headless CI box — the same trick that
keeps the whole suite pygame-free for the simulation tests.
"""

from __future__ import annotations

import itertools
import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

pygame = pytest.importorskip("pygame")

from countershift.core.config import load_config  # noqa: E402
from countershift.core.types import BossMode  # noqa: E402
from countershift.render.app import App  # noqa: E402


@pytest.fixture
def app():
    """A FRESH app per test.

    These used to share one module-scoped App, which made the tests order-dependent: by
    the third test the fight had already ended, so request_mode() returned False and the
    telegraph test failed with "could not enter slam". A render test that only passes in
    one order is worse than no test.
    """
    cfg = load_config("base")
    application = App(cfg, debug_policy=True, seed=1)
    yield application


def _tick(app, frames: int) -> None:
    for _ in range(frames):
        app.fight.step(app.keyboard.poll(1 / 60, app.fight.snapshot()))
        app.fx.update(app.fight.clock.now)


def test_app_builds_and_renders(app):
    _tick(app, 30)
    app._render()  # must not raise


def test_every_boss_mode_renders(app):
    for mode in (BossMode.CHASE, BossMode.RANGED, BossMode.SHIELD, BossMode.SLAM):
        # wait out the dwell rule rather than bypassing it
        for _ in range(200):
            if app.fight.boss.can_switch():
                break
            _tick(app, 1)
        app.fight.request_mode(mode, "render test")
        _tick(app, 12)
        app._render()


def test_telegraph_fraction_is_monotonic_during_a_wind_up(app):
    """The drawn tell must grow over the wind-up, not jump."""
    # SLAM has a cooldown, so wait for both the dwell AND the cooldown to clear
    for _ in range(600):
        if app.fight.boss.can_switch() and app.fight.boss.slam_cd <= 0:
            break
        _tick(app, 1)
    assert app.fight.request_mode(BossMode.SLAM, "test"), "could not enter slam"
    seen = []
    for _ in range(40):
        _tick(app, 1)
        snap = app.fight.snapshot()
        if snap.boss.mode == BossMode.SLAM and snap.boss.telegraph_active:
            seen.append(snap.boss.telegraph_fraction)
    assert seen, "slam never telegraphed"
    assert all(b >= a - 1e-6 for a, b in itertools.pairwise(seen)), "telegraph went backwards"
    assert max(seen) > 0.5, "telegraph never grew"


def test_hud_end_screen_draws(app):
    _tick(app, 30)
    result = app.fight.result()
    app.hud.draw_end(app.logical, result, "R restart")
