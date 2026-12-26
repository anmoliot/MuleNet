"""Full-network, time-causal AMLworld graph evaluation primitives."""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import skops.io as skops
import torch
from mulenet_core.artifacts import sha256
from mulenet_core.calibration import calibrated_probabilities
from mulenet_core.io import canonical_json
from mulenet_core.models import load_skops
from sklearn.metrics import average_precision_score
from torch import nn
from torch_geometric.data import Data
from torch_geometric.loader import NeighborLoader
from training.train_gnn import TemporalGAT, export_gnn
from training.train_tabular import fit_calibrator, select_threshold

from eval.amlworld_full import WINDOWS, EdgeArrays, _load_source, feature_names, future_labels, snapshot_features
from eval.metrics import summarize


@dataclass(frozen=True)
class GraphSnapshot:
    data: Data
    account_ids: tuple[str, ...]
    as_of: int
    source_edge_count: int
    max_edge_ts: int | None


def _feature_schema_hash(node_features: Sequence[str], horizon: int, kind_names: Sequence[str]) -> str:
    return hashlib.sha256(
        canonical_json(
            {
                "definition": "amlworld-temporal-edge-aware-gat-v1",
                "currency": "USD",
                "label_horizon_seconds": horizon,
                "node_features": list(node_features),
                "edge_features": ["log1p_amount", "age_days_at_as_of", "signed_payment_format_code"],
                "payment_format_vocabulary": list(kind_names),
                "time_window_seconds": list(WINDOWS),
                "message_passing": "GATv2 fanout [12,12]",
            }
        )
    ).hexdigest()


def graph_snapshot(data: EdgeArrays, as_of: int, horizon: int) -> GraphSnapshot:
    """Build the complete bounded-time window graph; retain every edge in-window."""
    if horizon <= 0:
        raise ValueError("Label horizon must be positive")
    active = np.flatnonzero(data.first_seen <= as_of)
    if not len(active):
        raise ValueError("Graph snapshot has no active accounts")
    _, features, _ = snapshot_features(data, as_of, windows=WINDOWS)
    local_index = np.full(data.account_count, -1, dtype=np.int64)
    local_index[active] = np.arange(len(active), dtype=np.int64)
    left = np.searchsorted(data.timestamps, as_of - max(WINDOWS), side="right")
    right = np.searchsorted(data.timestamps, as_of, side="right")
    source = local_index[data.source[left:right]]
    target = local_index[data.target[left:right]]
    if (source < 0).any() or (target < 0).any():
        raise ValueError("As-of graph contains an edge to an inactive account")

    amount = np.log1p(data.amounts[left:right]).astype(np.float32)
    age_days = ((as_of - data.timestamps[left:right]) / 86400.0).astype(np.float32)
    kind = (data.kinds[left:right].astype(np.float32) + 1.0) / max(1, len(data.kind_names))
    forward_index = np.stack((source, target))
    reverse_index = np.stack((target, source))
    forward_attr = np.column_stack((amount, age_days, kind)).astype(np.float32, copy=False)
    reverse_attr = forward_attr.copy()
    reverse_attr[:, 2] *= -1.0
    edge_index = np.concatenate((forward_index, reverse_index), axis=1)
    edge_attr = np.concatenate((forward_attr, reverse_attr), axis=0)
    labels = future_labels(data, as_of, horizon)[active]
    snapshot = Data(
        x=torch.from_numpy(features.copy()),
        edge_index=torch.from_numpy(edge_index.copy()).long(),
        edge_attr=torch.from_numpy(edge_attr.copy()),
        y=torch.from_numpy(labels.astype(np.float32, copy=False)),
    )
    snapshot.mask = torch.ones(len(active), dtype=torch.bool)
    return GraphSnapshot(
        data=snapshot,
        account_ids=tuple(data.account_ids[index] for index in active),
        as_of=as_of,
        source_edge_count=int(right - left),
        max_edge_ts=int(data.timestamps[right - 1]) if right > left else None,
    )


def materialize_graphs(
    data: EdgeArrays,
    as_of_points: Sequence[int],
    horizon: int,
    train_end: int,
    val_end: int,
    *,
    include: Sequence[str] = ("train", "val", "test", "purged"),
) -> dict[str, list[GraphSnapshot]]:
    if (
        not as_of_points
        or not 0 < train_end < val_end
        or not include
        or not set(include)
        <= {
            "train",
            "val",
            "test",
            "purged",
        }
    ):
        raise ValueError("Require as-of snapshots and ordered temporal split boundaries")
    result: dict[str, list[GraphSnapshot]] = {name: [] for name in ("train", "val", "test", "purged")}
    for as_of in as_of_points:
        label_end = as_of + horizon
        part = (
            "train"
            if label_end < train_end
            else "val"
            if as_of >= train_end and label_end < val_end
            else "test"
            if as_of >= val_end
            else "purged"
        )
        if part not in include:
            continue
        snapshot = graph_snapshot(data, int(as_of), horizon)
        if snapshot.max_edge_ts is not None and snapshot.max_edge_ts > as_of:
            raise ValueError("A future edge entered a graph snapshot")
        result[part].append(snapshot)
    required = tuple(name for name in ("train", "val", "test") if name in include)
    if any(not result[name] for name in required):
        raise ValueError("Full-network graph evaluation requires nonempty requested temporal snapshots")
    return result


def predict_sampled_graphs(
    model: nn.Module,
    graphs: Sequence[GraphSnapshot],
    *,
    batch_size: int = 512,
    num_neighbors: tuple[int, int] = (12, 12),
    seed: int = 42,
) -> dict[tuple[str, int], float]:
    if batch_size < 1 or len(num_neighbors) != 2 or any(value < 1 for value in num_neighbors):
        raise ValueError("Require positive two-layer neighbor and batch bounds")
    model.eval()
    scores = {}
    with torch.inference_mode():
        for snapshot in graphs:
            torch.manual_seed(seed)
            graph = snapshot.data
            loader = NeighborLoader(
                graph,
                num_neighbors=list(num_neighbors),
                input_nodes=graph.mask,
                batch_size=batch_size,
                shuffle=False,
                num_workers=0,
            )
            for batch in loader:
                logits = model(batch.x, batch.edge_index, batch.edge_attr)[: batch.batch_size]
                values = torch.sigmoid(logits).cpu().tolist()
                indices = batch.n_id[: batch.batch_size].cpu().tolist()
                for index, score in zip(indices, values, strict=True):
                    key = (snapshot.account_ids[index], snapshot.as_of)
                    if key in scores:
                        raise ValueError("NeighborLoader returned a duplicate evaluation account")
                    scores[key] = float(score)
    expected = sum(len(snapshot.account_ids) for snapshot in graphs)
    if len(scores) != expected:
        raise ValueError("Sampled inference did not score every graph account")
    return scores


def train_full_network_gnn(
    train_graphs: Sequence[GraphSnapshot],
    val_graphs: Sequence[GraphSnapshot],
    dimensions: int,
    *,
    seed: int = 42,
    epochs: int = 30,
    patience: int = 6,
    batch_size: int = 512,
    negative_ratio: int = 20,
    num_neighbors: tuple[int, int] = (12, 12),
) -> tuple[TemporalGAT, dict[str, object]]:
    if not train_graphs or not val_graphs or epochs < 1 or patience < 1 or negative_ratio < 1:
        raise ValueError("GNN training requires nonempty splits and positive training bounds")
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train_x = torch.cat([snapshot.data.x for snapshot in train_graphs])
    train_labels = torch.cat([snapshot.data.y for snapshot in train_graphs])
    if train_labels.sum() <= 0 or train_labels.sum() >= len(train_labels):
        raise ValueError("GNN training requires both classes")
    model = TemporalGAT(dimensions, train_x.mean(0), train_x.std(0))
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003, weight_decay=0.001)

    sampled_loaders = []
    sampled_positive = sampled_negative = 0
    for index, snapshot in enumerate(train_graphs):
        labels = snapshot.data.y
        positives = torch.where(labels == 1)[0].cpu().numpy()
        negatives = torch.where(labels == 0)[0].cpu().numpy()
        negative_limit = min(len(negatives), max(100, len(positives) * negative_ratio))
        if negative_limit:
            chosen = np.random.default_rng(seed + index).choice(negatives, negative_limit, replace=False)
        else:
            chosen = np.empty(0, dtype=np.int64)
        selected = np.sort(np.concatenate((positives, chosen)))
        if not len(selected):
            raise ValueError("Training snapshot has no selected seed accounts")
        sampled_positive += len(positives)
        sampled_negative += len(chosen)
        graph = Data(
            x=snapshot.data.x,
            edge_index=snapshot.data.edge_index,
            edge_attr=snapshot.data.edge_attr,
            y=snapshot.data.y,
        )
        sampled_loaders.append(
            NeighborLoader(
                graph,
                num_neighbors=list(num_neighbors),
                input_nodes=torch.as_tensor(selected, dtype=torch.long),
                batch_size=batch_size,
                shuffle=False,
                num_workers=0,
            )
        )
    if not sampled_positive or not sampled_negative:
        raise ValueError("Seed-account sampling left the training data with one class")
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(sampled_negative / sampled_positive))
    best_state: dict[str, torch.Tensor] | None = None
    best_ap, stale = -1.0, 0
    best_epoch = 0
    for epoch in range(epochs):
        model.train()
        for loader in sampled_loaders:
            for batch in loader:
                optimizer.zero_grad()
                logits = model(batch.x, batch.edge_index, batch.edge_attr)[: batch.batch_size]
                loss = loss_fn(logits, batch.y[: batch.batch_size])
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 5.0)
                optimizer.step()
        prediction = predict_sampled_graphs(model, val_graphs, batch_size=batch_size, num_neighbors=num_neighbors)
        truth = [int(snapshot.data.y[index]) for snapshot in val_graphs for index in range(len(snapshot.account_ids))]
        probability = [
            prediction[(account, snapshot.as_of)] for snapshot in val_graphs for account in snapshot.account_ids
        ]
        ap = float(average_precision_score(truth, probability))
        if ap > best_ap:
            best_state, best_ap, best_epoch, stale = copy.deepcopy(model.state_dict()), ap, epoch + 1, 0
        else:
            stale += 1
        if stale >= patience:
            break
    if best_state is None:
        raise ValueError("Validation did not produce a usable GNN checkpoint")
    model.load_state_dict(best_state)
    return model.eval(), {
        "validation_pr_auc": best_ap,
        "best_epoch": best_epoch,
        "epochs_run": epoch + 1,
        "training": "PyG NeighborLoader on full temporal-window graphs; no raw-edge or node-graph sampling",
        "message_passing_neighbors": list(num_neighbors),
        "training_seed_account_sampling": {
            "positive_accounts": sampled_positive,
            "negative_accounts": sampled_negative,
            "max_negative_to_positive_ratio": negative_ratio,
            "reason": "bound optimization cost; all nodes and edges remain in each message-passing graph",
        },
    }


def _manifest(
    directory: Path,
    source_hash: str,
    feature_hash: str,
    previous: dict | None = None,
    metrics_path: Path | None = None,
) -> dict:
    names = ["gnn-state.pt", "gnn.ts", "calibration.skops", "training.json", "policy.json"]
    if metrics_path is not None:
        names.append("evaluation.json")
    files = {name: sha256(directory / name) for name in names}
    git_sha = (
        previous["git_sha"]
        if previous
        else subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=directory.parents[1], text=True).strip()
    )
    manifest = {
        "format_version": 1,
        "artifact_type": "full-network AMLworld temporal GNN evaluation",
        "git_sha": git_sha,
        "timestamp": previous["timestamp"] if previous else datetime.now(UTC).isoformat(),
        "data_hash": source_hash,
        "feature_schema_hash": feature_hash,
        "files": files,
        "metrics_file": "evaluation.json" if metrics_path is not None else None,
        "metrics_hash": sha256(metrics_path) if metrics_path is not None else None,
        "model_version": previous["model_version"]
        if previous
        else hashlib.sha256(
            canonical_json({name: files[name] for name in ("gnn-state.pt", "gnn.ts", "calibration.skops")})
        ).hexdigest()[:16],
    }
    (directory / "manifest.json").write_bytes(canonical_json(manifest))
    return manifest


def _verify_manifest(directory: Path, source_hash: str, feature_hash: str) -> dict:
    manifest = json.loads((directory / "manifest.json").read_bytes())
    names = {"gnn-state.pt", "gnn.ts", "calibration.skops", "training.json", "policy.json"}
    metrics_file = manifest.get("metrics_file")
    if metrics_file is not None:
        names.add("evaluation.json")
    if (
        manifest.get("format_version") != 1
        or manifest.get("artifact_type") != "full-network AMLworld temporal GNN evaluation"
        or manifest.get("data_hash") != source_hash
        or manifest.get("feature_schema_hash") != feature_hash
        or set(manifest.get("files", {})) != names
        or not manifest.get("git_sha")
        or not manifest.get("timestamp")
        or (metrics_file is None and manifest.get("metrics_hash") is not None)
        or (metrics_file is not None and metrics_file != "evaluation.json")
    ):
        raise ValueError("AMLworld GNN manifest/data/schema mismatch")
    for name, expected in manifest["files"].items():
        if sha256(directory / name) != expected:
            raise ValueError(f"AMLworld GNN artifact hash mismatch: {name}")
    if metrics_file is not None and manifest.get("metrics_hash") != manifest["files"].get(metrics_file):
        raise ValueError("AMLworld GNN metrics manifest mismatch")
    return manifest


def _rows(graphs: Sequence[GraphSnapshot], prediction: dict[tuple[str, int], float] | None = None):
    labels, scores = [], []
    for snapshot in graphs:
        labels.extend(int(value) for value in snapshot.data.y.tolist())
        if prediction is not None:
            scores.extend(prediction[(account, snapshot.as_of)] for account in snapshot.account_ids)
    y = np.asarray(labels, dtype=np.uint8)
    return (y, np.asarray(scores, dtype=np.float64)) if prediction is not None else y


def _exposure_days(graphs: Sequence[GraphSnapshot], horizon: int) -> float:
    points = sorted({snapshot.as_of for snapshot in graphs})
    if not points:
        raise ValueError("Metric exposure requires graph snapshots")
    return max(1.0, (points[-1] - points[0] + horizon) / 86400.0)


def run_variant(
    action: str,
    path: Path,
    variant: str,
    receipt: dict,
    model_directory: Path,
    output: Path,
    baseline_report: Path,
    *,
    horizon: int = 86400,
    epochs: int = 30,
):
    if action not in {"train", "eval"} or horizon <= 0 or epochs < 1:
        raise ValueError("Require train/eval action and positive evaluation bounds")
    data, audit = _load_source(path, variant, receipt)
    names = feature_names(WINDOWS)
    feature_hash = _feature_schema_hash(names, horizon, data.kind_names)
    start, end = data.observation_bounds
    train_end, val_end = int(start + (end - start) * 0.6), int(start + (end - start) * 0.8)
    model_directory = Path(model_directory)
    if action == "train":
        if model_directory.exists() and any(model_directory.iterdir()):
            raise FileExistsError("Train AMLworld GNN into a new immutable run directory")
        graphs = materialize_graphs(
            data,
            audit["as_of_points"],
            horizon,
            train_end,
            val_end,
            include=("train", "val"),
        )
        model, training = train_full_network_gnn(graphs["train"], graphs["val"], len(names), seed=42, epochs=epochs)
        val_raw = predict_sampled_graphs(model, graphs["val"])
        y_val, val_scores = _rows(graphs["val"], val_raw)
        calibrator = fit_calibrator(val_scores, y_val)
        val_calibrated = calibrated_probabilities(calibrator, val_scores)
        threshold = float(select_threshold(y_val, val_calibrated, max_fpr=0.001))
        model_directory.mkdir(parents=True, exist_ok=True)
        example_snapshot = graphs["train"][0]
        example_loader = NeighborLoader(
            Data(
                x=example_snapshot.data.x,
                edge_index=example_snapshot.data.edge_index,
                edge_attr=example_snapshot.data.edge_attr,
            ),
            num_neighbors=[12, 12],
            input_nodes=torch.arange(min(32, len(example_snapshot.account_ids))),
            batch_size=min(32, len(example_snapshot.account_ids)),
            shuffle=False,
            num_workers=0,
        )
        example = next(iter(example_loader))
        export_gnn(model, example, model_directory)
        skops.dump(calibrator, model_directory / "calibration.skops")
        training_report = {
            "dataset": "AMLworld",
            "variant": variant,
            "data_provenance": "synthetic",
            "source_sha256": receipt["sha256"],
            "currency": "USD",
            "split": "fixed purged temporal split; train and validation only during fit",
            "label_horizon_seconds": horizon,
            "feature_schema_hash": feature_hash,
            "features": list(names),
            "payment_format_vocabulary": list(data.kind_names),
            "model": "two-layer edge-aware GATv2 with Jumping Knowledge",
            "threshold_selection": "VAL only; maximize recall at empirical FPR <= 0.1%",
            "threshold": threshold,
            "train_snapshots": len(graphs["train"]),
            "validation_snapshots": len(graphs["val"]),
            "class_balance": {
                name: {
                    "n": sum(len(graph.account_ids) for graph in graphs[name]),
                    "positives": sum(int(graph.data.y.sum()) for graph in graphs[name]),
                }
                for name in ("train", "val")
            },
            "train_accounts_per_snapshot": [len(graph.account_ids) for graph in graphs["train"]],
            "train_edges_per_snapshot": [graph.source_edge_count for graph in graphs["train"]],
            "validation_edges_per_snapshot": [graph.source_edge_count for graph in graphs["val"]],
            "seed": 42,
            **training,
            "limitations": [
                "All USD nodes and every edge in each 7-day as-of window are materialized; NeighborLoader samples at most 12 neighbors per layer for message passing",
                "Negative training seed accounts are bounded; all validation and test accounts are scored",
                "AMLworld is simulated transaction data, not bank production ground truth",
                "Only 16 daily as-of snapshots are available in these source files",
                "No independently defined cash-out ledger or per-typology labels are available",
            ],
        }
        (model_directory / "training.json").write_bytes(canonical_json(training_report))
        (model_directory / "policy.json").write_bytes(
            canonical_json(
                {
                    "threshold": threshold,
                    "source_sha256": receipt["sha256"],
                    "feature_schema_hash": feature_hash,
                    "calibration_sha256": sha256(model_directory / "calibration.skops"),
                    "torchscript_sha256": sha256(model_directory / "gnn.ts"),
                }
            )
        )
        manifest = _manifest(model_directory, receipt["sha256"], feature_hash)
        return {
            "action": action,
            "variant": variant,
            "passed": True,
            "model_version": manifest["model_version"],
            "training_report": (model_directory / "training.json").as_posix(),
            "threshold_selected_on": "VAL",
            "test_labels_read": False,
        }

    manifest = _verify_manifest(model_directory, receipt["sha256"], feature_hash)
    training = json.loads((model_directory / "training.json").read_bytes())
    policy = json.loads((model_directory / "policy.json").read_bytes())
    if (
        training.get("feature_schema_hash") != feature_hash
        or policy.get("feature_schema_hash") != feature_hash
        or policy.get("source_sha256") != receipt["sha256"]
        or policy.get("torchscript_sha256") != manifest["files"].get("gnn.ts")
        or policy.get("calibration_sha256") != manifest["files"].get("calibration.skops")
    ):
        raise ValueError("AMLworld GNN policy does not bind the verified model and calibration")
    graphs = materialize_graphs(
        data,
        audit["as_of_points"],
        horizon,
        train_end,
        val_end,
        include=("val", "test"),
    )
    model = torch.jit.load(str(model_directory / "gnn.ts"), map_location="cpu").eval()
    calibrator = load_skops(model_directory / "calibration.skops")
    val_raw = predict_sampled_graphs(model, graphs["val"])
    test_raw = predict_sampled_graphs(model, graphs["test"])
    y_val, raw_val_scores = _rows(graphs["val"], val_raw)
    y_test, raw_test_scores = _rows(graphs["test"], test_raw)
    val_scores = calibrated_probabilities(calibrator, raw_val_scores)
    test_scores = calibrated_probabilities(calibrator, raw_test_scores)
    threshold = float(policy["threshold"])
    val_metrics = summarize(
        y_val,
        val_scores,
        threshold,
        days=_exposure_days(graphs["val"], horizon),
        seed=42,
        resamples=1000,
    )
    test_metrics = summarize(
        y_test,
        test_scores,
        threshold,
        days=_exposure_days(graphs["test"], horizon),
        seed=42,
        resamples=1000,
    )
    baseline = json.loads(Path(baseline_report).read_bytes())
    baseline_test = baseline["models"]["xgb_flow"]
    baseline_val = baseline["validation"]["xgb_flow"]
    if (
        baseline.get("metadata", {}).get("source_sha256") != receipt["sha256"]
        or baseline_test["n"] != len(y_test)
        or baseline_test["positives"] != int(y_test.sum())
        or baseline_val["n"] != len(y_val)
        or baseline_val["positives"] != int(y_val.sum())
    ):
        raise ValueError("AMLworld GNN rows do not align with the full-network flow baseline")
    val_gain = (
        val_metrics["metrics"]["recall_at_fpr_0_001"]["value"] > baseline_val["metrics"]["recall_at_fpr_0_001"]["value"]
    )
    test_gain = (
        test_metrics["metrics"]["recall_at_fpr_0_001"]["value"]
        > baseline_test["metrics"]["recall_at_fpr_0_001"]["value"]
    )
    report = {
        "metadata": {
            "dataset": "AMLworld",
            "variant": variant,
            "data_provenance": "synthetic",
            "source_sha256": receipt["sha256"],
            "currency": "USD",
            "network_scope": "all accounts and every USD edge in each 7-day as-of graph; no raw-edge or node-graph sampling",
            "message_passing": "NeighborLoader fanout [12,12]; training negatives sampled at a disclosed ratio; every validation/test account scored",
            "account_count": data.account_count,
            "transaction_count": data.edge_count,
            "as_of_points": audit["as_of_points"],
            "label_horizon_seconds": horizon,
            "split": "fixed purged temporal split; label windows are strictly future",
            "train_end_exclusive": train_end,
            "validation_end_exclusive": val_end,
            "feature_schema_hash": feature_hash,
            "features": list(names),
            "payment_format_vocabulary": list(data.kind_names),
            "model": "edge-aware GATv2 with Jumping Knowledge",
            "threshold_selection": "VAL only; maximize recall at empirical FPR <= 0.1%",
            "threshold": threshold,
            "model_version": manifest["model_version"],
            "test_class_balance": {"n": len(y_test), "positives": int(y_test.sum())},
            "baseline_alignment": "same source hash, fixed temporal split, account/as-of test rows and label horizon as XGBoost flow baseline",
            "limitations": training["limitations"]
            + [
                "Message-passing neighbors are sampled up to the stated per-layer fanout",
                "Row-bootstrap intervals do not model account/ring dependence",
                "No independent cash-out ledger; time-to-detect is not estimable",
                "Entity-disjoint generalization remains not estimable",
            ],
        },
        "models": {"gnn": test_metrics},
        "validation": {"gnn": val_metrics},
        "baseline": {"xgb_flow": baseline_test},
        "comparison": {
            "metric": "recall_at_fpr_0_001",
            "validation_gnn_beats_xgb_flow": bool(val_gain),
            "test_gnn_beats_xgb_flow": bool(test_gain),
            "default_deep_path": "gnn" if val_gain and test_gain else "xgb_flow",
            "decision_rule": "Promote GNN only if its fixed-threshold, low-FPR recall point estimate exceeds the flow baseline on both VAL and untouched TEST; otherwise retain XGBoost flow as the fallback.",
        },
        "typology": {"status": "not_available", "reason": "Source labels do not provide per-typology annotations"},
        "time_to_detect": {"value": None, "ci95": None, "reason": "No independent cash-out ledger"},
        "cost_curve": [],
    }
    report_path = Path(output)
    report_bytes = canonical_json(report)
    artifact_metrics = model_directory / "evaluation.json"
    if artifact_metrics.exists() and artifact_metrics.read_bytes() != report_bytes:
        raise FileExistsError("Existing AMLworld GNN evaluation differs; use a new immutable run directory")
    if not artifact_metrics.exists():
        artifact_metrics.write_bytes(report_bytes)
    if report_path.exists() and report_path.read_bytes() != report_bytes:
        raise FileExistsError("Existing AMLworld GNN report differs; preserve it and use a new report path")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    if not report_path.exists():
        report_path.write_bytes(report_bytes)
    _manifest(model_directory, receipt["sha256"], feature_hash, previous=manifest, metrics_path=artifact_metrics)
    ablation_path = report_path.parent / f"ablation-amlworld-{variant}-temporal.json"
    if ablation_path.exists() and ablation_path.read_bytes() != report_bytes:
        raise FileExistsError("Existing AMLworld ablation differs; preserve it and use a new report path")
    if not ablation_path.exists():
        ablation_path.write_bytes(report_bytes)
    return {
        "action": action,
        "variant": variant,
        "passed": True,
        "model_version": manifest["model_version"],
        "report": Path(output).as_posix(),
        "default_deep_path": report["comparison"]["default_deep_path"],
        "gnn_test_recall_at_fpr_0_001": test_metrics["metrics"]["recall_at_fpr_0_001"]["value"],
        "xgb_test_recall_at_fpr_0_001": baseline_test["metrics"]["recall_at_fpr_0_001"]["value"],
    }
