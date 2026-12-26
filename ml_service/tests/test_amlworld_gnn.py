import json

import eval.amlworld_gnn as amlworld_gnn
import numpy as np
import pytest
import torch
from eval.amlworld_full import encode_events
from eval.amlworld_gnn import (
    GraphSnapshot,
    graph_snapshot,
    materialize_graphs,
    predict_sampled_graphs,
    train_full_network_gnn,
)
from eval.metrics import summarize
from mulenet_core.schema import Transaction
from torch_geometric.data import Data
from training.train_gnn import TemporalGAT


def event(txid, source, target, ts, *, fraud=False, kind="TRANSFER"):
    return Transaction(
        transaction_id=txid,
        source=source,
        target=target,
        ts=ts,
        amount=100.0,
        currency="USD",
        kind=kind,
        fraud=fraud,
    )


def small_snapshot(as_of, labels):
    account_ids = tuple(f"a{index}" for index in range(len(labels)))
    edge_index = torch.tensor([[0, 1, 2, 3], [1, 2, 3, 0]], dtype=torch.long)
    graph = Data(
        x=torch.arange(len(labels) * 4, dtype=torch.float32).reshape(len(labels), 4),
        edge_index=edge_index,
        edge_attr=torch.ones((edge_index.shape[1], 3), dtype=torch.float32),
        y=torch.tensor(labels, dtype=torch.float32),
    )
    graph.mask = torch.ones(len(labels), dtype=torch.bool)
    return GraphSnapshot(graph, account_ids, as_of, edge_index.shape[1], as_of)


def test_graph_snapshot_keeps_every_asof_window_edge_and_excludes_future_edges():
    events = (
        event("1", "a", "b", 100, kind="Wire"),
        event("2", "b", "c", 200, kind="Cheque"),
        event("3", "c", "a", 900000, fraud=True, kind="Cash"),
    )
    data = encode_events(events)
    snapshot = graph_snapshot(data, 200, 100)

    assert snapshot.source_edge_count == 2
    assert snapshot.max_edge_ts == 200
    assert snapshot.data.edge_index.shape[1] == 4
    assert snapshot.account_ids == ("a", "b", "c")
    assert {round(value, 2) for value in snapshot.data.edge_attr[:, 2].abs().tolist()} == {0.33, 0.67}
    assert snapshot.data.y.tolist() == [0.0, 0.0, 0.0]


def test_future_edges_cannot_change_graph_features_or_message_passing_inputs():
    past = (event("1", "a", "b", 100), event("2", "b", "c", 200))
    before = graph_snapshot(encode_events(past), 200, 10)
    after = graph_snapshot(encode_events((*past, event("3", "c", "d", 205, fraud=True))), 200, 10)

    assert before.account_ids == after.account_ids
    assert before.source_edge_count == after.source_edge_count
    torch.testing.assert_close(before.data.x, after.data.x, atol=0, rtol=0)
    torch.testing.assert_close(before.data.edge_index, after.data.edge_index, atol=0, rtol=0)
    torch.testing.assert_close(before.data.edge_attr, after.data.edge_attr, atol=0, rtol=0)


def test_materialization_uses_temporal_split_and_scores_all_nodes():
    data = encode_events(
        (
            event("1", "a", "b", 100),
            event("2", "b", "c", 200),
            event("3", "c", "a", 300),
            event("4", "a", "b", 321, fraud=True),
        )
    )
    parts = materialize_graphs(data, (100, 200, 300), 20, 150, 250)
    assert [graph.as_of for graph in parts["train"]] == [100]
    assert [graph.as_of for graph in parts["val"]] == [200]
    assert [graph.as_of for graph in parts["test"]] == [300]
    assert all(
        graph.max_edge_ts is None or graph.max_edge_ts <= graph.as_of for graphs in parts.values() for graph in graphs
    )

    model = TemporalGAT(parts["test"][0].data.x.shape[1]).eval()
    result = predict_sampled_graphs(model, parts["test"], batch_size=2, num_neighbors=(2, 2))
    assert len(result) == len(parts["test"][0].account_ids)
    assert all(np.isfinite(value) and 0 <= value <= 1 for value in result.values())


def test_training_materialization_never_reads_test_label_windows(monkeypatch):
    data = encode_events(
        (
            event("1", "a", "b", 100),
            event("2", "b", "c", 200),
            event("3", "c", "a", 300, fraud=True),
        )
    )
    observed = []
    original = amlworld_gnn.future_labels

    def observe(events, as_of, horizon):
        observed.append(as_of)
        return original(events, as_of, horizon)

    monkeypatch.setattr(amlworld_gnn, "future_labels", observe)
    amlworld_gnn.materialize_graphs(data, (100, 200, 300), 20, 150, 250, include=("train", "val"))
    assert observed == [100, 200]


def test_full_network_gnn_training_is_seeded_and_uses_validation_stopping():
    train_graph = small_snapshot(100, (1, 0, 1, 0))
    val_graph = small_snapshot(200, (1, 0, 0, 1))
    model, report = train_full_network_gnn(
        [train_graph],
        [val_graph],
        4,
        seed=7,
        epochs=2,
        patience=1,
        batch_size=2,
        negative_ratio=2,
        num_neighbors=(2, 2),
    )
    assert model.training is False
    assert report["best_epoch"] in {1, 2}
    assert report["training_seed_account_sampling"]["positive_accounts"] == 2
    assert report["training_seed_account_sampling"]["negative_accounts"] == 2


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"batch_size": 0}, "positive two-layer"),
        ({"num_neighbors": (0, 2)}, "positive two-layer"),
    ],
)
def test_sampled_inference_rejects_invalid_bounds(kwargs, message):
    with pytest.raises(ValueError, match=message):
        predict_sampled_graphs(TemporalGAT(4), [small_snapshot(1, (1, 0, 1, 0))], **kwargs)


def test_graph_snapshot_rejects_invalid_horizon():
    with pytest.raises(ValueError, match="horizon"):
        graph_snapshot(encode_events((event("1", "a", "b", 100),)), 100, 0)


def test_train_eval_writes_hash_bound_full_network_gnn_report(tmp_path, monkeypatch):
    events = [
        event("base-1", "a", "b", 1, kind="Wire"),
        event("base-2", "b", "c", 2, kind="Cheque"),
        event("base-3", "c", "d", 3),
    ]
    points = (100, 200, 300, 400, 500, 600, 700, 800, 850, 900)
    events.extend(event(f"future-{point}", "a", "b", point + 5, fraud=True) for point in points)
    data = encode_events(events)
    audit = {"as_of_points": list(points)}
    monkeypatch.setattr(amlworld_gnn, "_load_source", lambda *args: (data, audit))
    monkeypatch.setattr(amlworld_gnn.subprocess, "check_output", lambda *args, **kwargs: "fixture-git-sha")

    split = materialize_graphs(data, points, 10, 543, 724, include=("val", "test"))
    validation = np.asarray([int(value) for graph in split["val"] for value in graph.data.y.tolist()])
    test = np.asarray([int(value) for graph in split["test"] for value in graph.data.y.tolist()])
    baseline = {
        "metadata": {"source_sha256": "fixture-source"},
        "models": {"xgb_flow": summarize(test, np.linspace(0.1, 0.9, len(test)), 0.5, resamples=1000)},
        "validation": {"xgb_flow": summarize(validation, np.linspace(0.1, 0.9, len(validation)), 0.5, resamples=1000)},
    }
    baseline_path = tmp_path / "baseline.json"
    baseline_path.write_text(json.dumps(baseline))
    artifact = tmp_path / "artifacts" / "fixture-gnn"
    output = tmp_path / "reports" / "metrics.json"
    receipt = {"sha256": "fixture-source"}

    trained = amlworld_gnn.run_variant(
        "train", tmp_path / "fixture.csv", "HI-Small", receipt, artifact, output, baseline_path, horizon=10, epochs=1
    )
    evaluated = amlworld_gnn.run_variant(
        "eval", tmp_path / "fixture.csv", "HI-Small", receipt, artifact, output, baseline_path, horizon=10, epochs=1
    )

    report = json.loads(output.read_bytes())
    manifest = json.loads((artifact / "manifest.json").read_bytes())
    assert trained["test_labels_read"] is False
    assert evaluated["passed"] is True
    assert report["models"]["gnn"]["n"] == len(test)
    assert report["models"]["gnn"]["positives"] == int(test.sum())
    assert report["comparison"]["default_deep_path"] in {"gnn", "xgb_flow"}
    assert manifest["metrics_hash"] == amlworld_gnn.sha256(artifact / "evaluation.json")
    (artifact / "gnn.ts").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="artifact hash mismatch"):
        amlworld_gnn._verify_manifest(artifact, receipt["sha256"], manifest["feature_schema_hash"])
