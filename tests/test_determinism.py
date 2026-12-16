from pathlib import Path

from countershift.core.config import load_config
from countershift.core.rng import Rng
from countershift.play.bots import BotFactory
from countershift.play.fight import Fight
from countershift.play.replay import ReplayHeader, ReplayRecorder, ReplaySource


def run(seed):
    cfg = load_config()
    fight = Fight(
        cfg, player_controller=BotFactory.build("random", Rng(seed)), seed=seed, max_seconds=2
    )
    while fight.step():
        pass
    return fight.result()


def test_same_seed_same_outcome():
    a, b = run(3), run(3)
    assert a.outcome == b.outcome and a.duration == b.duration and a.damage_dealt == b.damage_dealt


def test_different_seed_differs():
    assert run(3).seed != run(4).seed


def test_rng_fork_is_stable():
    a = Rng(7)
    x = [a.fork("rusher").random() for _ in range(10)]
    a.fork("new_stream")
    y = [a.fork("rusher").random() for _ in range(10)]
    assert x == y


def test_replay_divergence_is_zero_frames(tmp_path):
    cfg = load_config()
    seed = 9
    recorder = ReplayRecorder()
    recorder.start(ReplayHeader("1", cfg.cfg_hash(), seed, "random", "static", "1.2.0"))
    original = Fight(
        cfg,
        player_controller=BotFactory.build("random", Rng(seed)),
        player_kind="random",
        seed=seed,
        max_seconds=2,
        replay_recorder=recorder,
    )
    while original.step():
        pass
    path = recorder.stop(Path(tmp_path) / "fight.jsonl")
    replay = Fight(
        cfg, player_controller=ReplaySource(path), player_kind="random", seed=seed, max_seconds=2
    )
    while replay.step():
        pass
    assert replay.result().duration == original.result().duration
    assert replay.result().damage_dealt == original.result().damage_dealt
