from __future__ import annotations

from countershift.modeling.dataset import CorpusBuilder, CorpusSpec
from countershift.play.corpus import SimulatedCorpusRunner


def test_corpus_contains_policy_and_fight_provenance(cfg):
    frame = CorpusBuilder().build(
        CorpusSpec(
            seed=2,
            n_fights=2,
            fight_seconds=8.0,
            archetypes=("berserker",),
            boss_policies=("static_shield", "static_ranged"),
        ),
        SimulatedCorpusRunner(cfg),
    )
    assert not frame.empty
    assert set(frame["boss_policy"]) <= {"static_shield", "static_ranged"}
    assert set(frame["fight_id"]) <= {"fight_0000", "fight_0001"}
