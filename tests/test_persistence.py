from __future__ import annotations

from countershift.persistence.store import Store


def test_store_round_trip_and_schema_validation(tmp_path):
    store = Store(tmp_path)
    store.save("state.json", {"value": 3}, feature_schema="1.2.0", config_hash="abc")
    loaded = store.load("state.json", expect_schema="1.2.0")
    assert loaded.payload == {"value": 3}
    assert store.describe("state.json")["config_hash"] == "abc"


def test_store_binary_round_trip(tmp_path):
    store = Store(tmp_path)
    store.save("state.bin", {"value": 3}, feature_schema="1.2.0", config_hash="abc", binary=True)
    assert store.load("state.bin", expect_schema="1.2.0").payload["value"] == 3
