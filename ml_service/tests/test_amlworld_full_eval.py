import eval.amlworld_full as amlworld_full
import numpy as np
import pytest
from eval.amlworld_full import encode_events, future_labels, snapshot_features
from mulenet_core.artifacts import sha256
from mulenet_core.features import extract_features
from mulenet_core.io import canonical_json
from mulenet_core.schema import FeatureConfig, Transaction


def event(transaction_id, source, target, ts, amount, fraud=False, currency="USD"):
    return Transaction(
        transaction_id=transaction_id,
        source=source,
        target=target,
        ts=ts,
        amount=amount,
        currency=currency,
        fraud=fraud,
    )


def test_streamed_full_network_features_match_shared_asof_flow_semantics():
    events = (
        event("1", "a", "b", 100, 80),
        event("2", "a", "b", 120, 20),
        event("3", "c", "b", 130, 50),
        event("4", "b", "a", 145, 45),
        event("5", "c", "a", 170, 35),
        event("6", "b", "c", 205, 30, fraud=True),
        event("7", "x", "y", 150, 500, currency="EUR"),
    )
    data = encode_events(events)
    active, matrix, names = snapshot_features(data, 200)
    index = {account: row for row, account in enumerate(data.account_ids)}
    config = FeatureConfig(currency="USD")
    for account in ("a", "b", "c"):
        shared = extract_features(events, account, 200, config)
        for name in names:
            np.testing.assert_allclose(matrix[index[account], names.index(name)], shared[name], atol=1e-9)
    assert set(data.account_ids) == {"a", "b", "c"}
    assert len(active) == 3


def test_future_flagged_edge_changes_labels_but_not_asof_features():
    past = (
        event("1", "a", "b", 100, 20),
        event("2", "b", "c", 150, 15),
    )
    future = event("3", "c", "a", 205, 10, fraud=True)
    before = encode_events(past)
    after = encode_events((*past, future))
    _, before_features, before_names = snapshot_features(before, 200)
    _, after_features, after_names = snapshot_features(after, 200)
    np.testing.assert_array_equal(before_names, after_names)
    np.testing.assert_allclose(before_features, after_features, atol=0)
    assert int(future_labels(after, 200, 10).sum()) == 2
    assert int(future_labels(before, 200, 10).sum()) == 0


def test_unordered_rows_are_sorted_without_dropping_or_sampling_edges():
    data = encode_events((event("2", "b", "c", 200, 10), event("1", "a", "b", 100, 20)))
    assert data.edge_count == 2
    assert data.timestamps.tolist() == [100, 200]
    assert data.source_rows == 2


def test_training_partition_materialization_never_reads_test_labels(monkeypatch):
    data = encode_events(
        (
            event("1", "a", "b", 100, 20),
            event("2", "b", "c", 150, 15),
            event("3", "c", "a", 205, 10, fraud=True),
        )
    )
    original = amlworld_full.future_labels
    observed = []

    def observe_labels(events, as_of, horizon):
        observed.append(as_of)
        return original(events, as_of, horizon)

    monkeypatch.setattr(amlworld_full, "future_labels", observe_labels)
    splits = amlworld_full.materialize_temporal(
        data, (100, 150, 200), 20, 150, 200, windows=(100,), include=("train", "val")
    )
    assert observed == [100, 150]
    assert len(splits["train"]["labels"]) == 2
    assert len(splits["val"]["labels"]) == 3
    assert len(splits["test"]["labels"]) == 0


def test_evaluation_manifest_binds_model_data_schema_and_metrics(tmp_path):
    model = tmp_path / "flow-xgb.ubj"
    calibration = tmp_path / "calibration.skops"
    model.write_bytes(b"safe-xgboost-model")
    calibration.write_bytes(b"safe-skops-calibrator")
    (tmp_path / "training.json").write_bytes(b"{}")
    (tmp_path / "policy.json").write_bytes(
        canonical_json(
            {
                "source_sha256": "data-hash",
                "feature_schema_hash": "schema-hash",
                "model_sha256": sha256(model),
                "calibration_sha256": sha256(calibration),
            }
        )
    )
    manifest = amlworld_full._manifest(tmp_path, "data-hash", "schema-hash")
    assert manifest["data_hash"] == "data-hash"
    assert manifest["feature_schema_hash"] == "schema-hash"
    assert manifest["git_sha"] and manifest["timestamp"]
    assert amlworld_full._verify_model(tmp_path, "data-hash", "schema-hash")["metrics_hash"] is None

    evaluation = tmp_path / "evaluation.json"
    evaluation.write_bytes(canonical_json({"measured": True}))
    manifest = amlworld_full._manifest(tmp_path, "data-hash", "schema-hash", metrics_path=evaluation, previous=manifest)
    assert manifest["metrics_hash"] == sha256(evaluation)
    assert amlworld_full._verify_model(tmp_path, "data-hash", "schema-hash")["metrics_file"] == "evaluation.json"
    evaluation.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="artifact hash mismatch"):
        amlworld_full._verify_model(tmp_path, "data-hash", "schema-hash")
