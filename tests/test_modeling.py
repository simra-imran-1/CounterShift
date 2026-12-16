import numpy as np
from countershift.modeling.dataset import CorpusBuilder
from countershift.modeling.evaluate_model import evaluate
from countershift.telemetry.features import FEATURE_NAMES


def row(i, style):
    return {
        "fight_id": f"f{i}",
        "style_label": style,
        "label_ambiguous": style == "unknown",
        "bot_kind": "random",
        "avg_distance": 100,
        "attack_rate": 2,
        "dodge_rate": 0,
        "idle_ratio": 0,
        "closing_speed": -1,
        "range_volatility": 1,
        "attack_after_telegraph_rate": 0,
        "dodge_on_telegraph_ratio": 0,
        "damage_taken_rate": 1,
        "hit_and_run_index": 0,
    }


def test_split_is_fight_disjoint():
    df = __import__("pandas").DataFrame(
        [row(i, s) for i, s in enumerate(("aggressive", "defensive", "hit_and_run", "unknown") * 2)]
    )
    a, b = CorpusBuilder.split_by_fight(df, 0.5, 0)
    assert set(a.fight_id).isdisjoint(set(b.fight_id))


def test_training_view_excludes_ambiguous():
    df = __import__("pandas").DataFrame([row(0, "unknown"), row(1, "aggressive")])
    features, _y, _g = CorpusBuilder.training_view(df)
    assert len(features) == 1 and list(features.columns) == list(FEATURE_NAMES)


def test_evaluate_known_values():
    result = evaluate(
        np.array(["aggressive", "defensive", "hit_and_run"]),
        np.array(["aggressive", "defensive", "hit_and_run"]),
    )
    assert result["accuracy"] == 1.0 and result["macro_f1"] == 1.0
