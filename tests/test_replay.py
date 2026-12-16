from __future__ import annotations

from countershift.entities.intent import Intent
from countershift.play.replay import ReplayHeader, ReplayRecorder, ReplaySource


def test_replay_round_trip(tmp_path):
    recorder = ReplayRecorder()
    recorder.start(ReplayHeader("1", "cfg", 4, "rusher", "static_chase", "1.2.0"))
    recorder.record(0.0, Intent(move=(1.0, 0.0), attack_pressed=True), "chase")
    path = recorder.stop(tmp_path / "fight.jsonl")
    source = ReplaySource(path)
    intent = source.poll(1 / 60, None)
    assert source.header.seed == 4
    assert intent.move == (1.0, 0.0)
    assert intent.attack_pressed
