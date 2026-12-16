from __future__ import annotations

from countershift.core.types import PlayerStyle
from countershift.play.ai_controller import FakeStyleSource
from countershift.telemetry.features import FeatureVector


def test_fake_live_style_source_preserves_stable_label():
    source = FakeStyleSource(
        [PlayerStyle.UNKNOWN, PlayerStyle.AGGRESSIVE],
        FeatureVector({}, 0.0, 1.0, 20),
    )
    assert source.update(None)[0] == PlayerStyle.UNKNOWN
    assert source.update(None)[0] == PlayerStyle.AGGRESSIVE
