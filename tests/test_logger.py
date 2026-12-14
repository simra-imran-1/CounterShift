from countershift.core.events import Event, EventKind
from countershift.telemetry.features import FEATURE_NAMES, FeatureVector
from countershift.telemetry.logger import FightLogger, SweepIndex


def test_fight_logger_writes_contract(tmp_path):
    logger = FightLogger(tmp_path, "f1", {"fight_id": "f1", "style_true": "aggressive"})
    logger.log_event(Event(EventKind.PLAYER_ATTACK, 1.0, {"amount": 2}))
    logger.log_features(
        FeatureVector({n: 0.0 for n in FEATURE_NAMES}, 0, 1, 20), "chase", "aggressive"
    )
    logger.close({"outcome": "draw"})
    assert (
        (tmp_path / "f1" / "manifest.json").exists()
        and (tmp_path / "f1" / "events.csv").exists()
        and (tmp_path / "f1" / "samples.csv").exists()
        and (tmp_path / "f1" / "outcome.json").exists()
    )


def test_sweep_index_flush(tmp_path):
    index = SweepIndex(tmp_path)
    index.add("f1", {"policy": "static", "bot": "rusher"})
    assert index.flush().exists()
