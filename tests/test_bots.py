from countershift.core.rng import Rng
from countershift.core.types import Action, BossMode, BossSnapshot, PlayerSnapshot, WorldSnapshot
from countershift.play.bots import BotFactory


def world():
    p = PlayerSnapshot((100, 100), (0, 0), 100, 100, (1, 0), False, 0, 0, Action.IDLE)
    b = BossSnapshot((200, 100), (0, 0), 100, 100, BossMode.CHASE, 0, False, 0, 0, False)
    return WorldSnapshot(0, 900, 500, p, b)


def test_all_bots_poll_deterministically():
    for kind in ("rusher", "kiter", "camper", "random", "noisy_human", "blended"):
        bot = BotFactory.build(kind, Rng(2))
        bot.reset(world())
        assert bot.poll(1 / 60, world()) is not None


def test_same_bot_seed_same_intent():
    a = BotFactory.build("random", Rng(4))
    b = BotFactory.build("random", Rng(4))
    a.reset(world())
    b.reset(world())
    assert a.poll(1 / 60, world()) == b.poll(1 / 60, world())
