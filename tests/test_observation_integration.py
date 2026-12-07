from countershift.core.events import EventBus, EventKind
from countershift.core.types import PlayerStyle
from countershift.entities.intent import Intent
from countershift.play.fight import Fight
from countershift.play.observation import Observation


def test_observation_is_a_resettable_style_source(cfg):
    observation = Observation(cfg, bus=EventBus())
    style, confidence, features = observation.update(None)
    assert style == PlayerStyle.UNKNOWN
    assert confidence == 0.0
    assert features.samples == 0

    observation.style = PlayerStyle.AGGRESSIVE
    observation.confidence = 0.9
    observation.reset()
    assert observation.update(None)[0] == PlayerStyle.UNKNOWN
    assert observation.update(None)[1] == 0.0


def test_dodge_event_is_emitted_once(cfg):
    bus = EventBus()
    fight = Fight(cfg, bus=bus, max_seconds=1.0)
    fight.step(Intent(move=(1.0, 0.0), dodge_pressed=True))
    for _ in range(4):
        fight.step(Intent(move=(1.0, 0.0)))
    dodges = [event for event in bus.peek(100) if event.kind == EventKind.PLAYER_DODGE]
    assert len(dodges) == 1
