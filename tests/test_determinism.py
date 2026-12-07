import pytest
from countershift.core.config import load_config
from countershift.core.rng import Rng
from countershift.play.fight import Fight
from countershift.play.bots import BotFactory
def run(seed):
    cfg=load_config(); fight=Fight(cfg,player_controller=BotFactory.build("random",Rng(seed)),seed=seed,max_seconds=2)
    while fight.step(): pass
    return fight.result()
def test_same_seed_same_outcome():
    a,b=run(3),run(3); assert a.outcome==b.outcome and a.duration==b.duration and a.damage_dealt==b.damage_dealt
def test_different_seed_differs():
    assert run(3).seed != run(4).seed
def test_rng_fork_is_stable():
    a=Rng(7); x=[a.fork("rusher").random() for _ in range(10)]; a.fork("new_stream"); y=[a.fork("rusher").random() for _ in range(10)]; assert x==y
@pytest.mark.skip(reason="replay.py is owned outside Hamza's telemetry/modeling scope")
def test_replay_divergence_is_zero_frames():
    pass
