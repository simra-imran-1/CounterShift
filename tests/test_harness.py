from __future__ import annotations

from countershift.evaluation.harness import SweepRunner


def test_harness_cell_honours_difficulty_and_records_result():
    row = SweepRunner._run_cell(
        "static_chase",
        "rusher",
        0,
        max_fight_seconds=2.0,
        config_path="base",
        save_logs=False,
        difficulty="easy",
    )
    assert row["difficulty"] == "easy"
    assert row["player_max_hp"] == 520
    assert row["boss_max_hp"] == 1630
    assert row["outcome"] in {"boss_win", "player_win", "draw", "aborted"}


def test_harness_cell_is_seed_deterministic():
    kwargs = dict(
        max_fight_seconds=2.0,
        config_path="base",
        save_logs=False,
        difficulty="medium",
    )
    left = SweepRunner._run_cell("static_chase", "rusher", 3, **kwargs)
    right = SweepRunner._run_cell("static_chase", "rusher", 3, **kwargs)
    for key in ("outcome", "duration", "boss_dmg", "player_dmg", "mode_counts", "style_counts"):
        assert left[key] == right[key]
