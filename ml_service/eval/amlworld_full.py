"""Leakage-audited, full-USD-network account-flow baseline for AMLworld."""

from __future__ import annotations

import hashlib
import json
import subprocess
from array import array
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import skops.io as sio
import xgboost as xgb
from mulenet_core.artifacts import sha256
from mulenet_core.calibration import calibrated_probabilities
from mulenet_core.io import canonical_json, iter_amlworld
from mulenet_core.models import load_skops
from training.train_tabular import fit_calibrator, select_threshold, train_xgb

from eval.metrics import summarize
from eval.run_eval import figures

ROOT = Path(__file__).resolve().parents[2]
WINDOWS = (3600, 86400, 604800)
WINDOW_FEATURES = (
    "in_degree",
    "out_degree",
    "log_recv",
    "log_sent",
    "unique_in",
    "unique_out",
    "counterparty_entropy",
    "pass_through_ratio",
)


@dataclass(frozen=True)
class EdgeArrays:
    source: np.ndarray
    target: np.ndarray
    timestamps: np.ndarray
    amounts: np.ndarray
    kinds: np.ndarray
    kind_names: tuple[str, ...]
    fraud: np.ndarray
    account_ids: tuple[str, ...]
    first_seen: np.ndarray
    source_rows: int
    observation_bounds: tuple[int, int]

    @property
    def account_count(self):
        return len(self.account_ids)

    @property
    def edge_count(self):
        return len(self.timestamps)


def feature_names(windows=WINDOWS):
    return ("account_age_seconds", "account_age_known") + tuple(
        f"{name}_{window}s" for window in windows for name in WINDOW_FEATURES
    )


def schema_hash(currency, horizon, names):
    payload = {
        "definition": "amlworld-full-usd-flow-v1; timestamps <= as_of; labels strictly future",
        "currency": currency,
        "horizon_seconds": horizon,
        "windows_seconds": WINDOWS,
        "features": names,
    }
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def encode_events(events, currency="USD"):
    account_index = {}
    account_ids = []
    first_seen = []
    sources, targets = array("I"), array("I")
    timestamps, amounts, kinds, fraud = array("q"), array("d"), array("B"), array("b")
    kind_lookup, kind_names = {}, []
    source_rows, start, end, previous, ordered = 0, None, None, None, True

    def index_for(account_id):
        index = account_index.get(account_id)
        if index is None:
            index = len(account_ids)
            account_index[account_id] = index
            account_ids.append(account_id)
            first_seen.append(None)
        return index

    for event in events:
        source_rows += 1
        start = event.ts if start is None else min(start, event.ts)
        end = event.ts if end is None else max(end, event.ts)
        if previous is not None and event.ts < previous:
            ordered = False
        previous = event.ts
        if event.currency != currency:
            continue
        if event.fraud is None:
            raise ValueError("AMLworld future labels must be known; unknown is not negative")
        source = index_for(event.source)
        target = index_for(event.target)
        for node in {source, target}:
            if first_seen[node] is None or event.ts < first_seen[node]:
                first_seen[node] = event.ts
        sources.append(source)
        targets.append(target)
        timestamps.append(event.ts)
        amounts.append(event.amount)
        if event.kind not in kind_lookup:
            if len(kind_names) >= 255:
                raise ValueError("AMLworld has too many payment formats for the edge-attribute schema")
            kind_lookup[event.kind] = len(kind_names)
            kind_names.append(event.kind)
        kinds.append(kind_lookup[event.kind])
        fraud.append(int(event.fraud))
    if not source_rows or not timestamps or start is None or end is None:
        raise ValueError("Full-network evaluation requires nonempty source rows and selected-currency edges")

    ts = np.frombuffer(timestamps, dtype=np.int64)
    source = np.frombuffer(sources, dtype=np.uint32)
    target = np.frombuffer(targets, dtype=np.uint32)
    amount = np.frombuffer(amounts, dtype=np.float64)
    kind = np.frombuffer(kinds, dtype=np.uint8)
    labels = np.frombuffer(fraud, dtype=np.int8)
    if not ordered:
        order = np.argsort(ts, kind="stable")
        ts, source, target, amount, kind, labels = (
            values[order] for values in (ts, source, target, amount, kind, labels)
        )
    return EdgeArrays(
        source=source,
        target=target,
        timestamps=ts,
        amounts=amount,
        kinds=kind,
        kind_names=tuple(kind_names),
        fraud=labels.astype(bool, copy=False),
        account_ids=tuple(account_ids),
        first_seen=np.asarray(first_seen, dtype=np.int64),
        source_rows=source_rows,
        observation_bounds=(start, end),
    )


def _window_aggregates(source, target, amounts, account_count):
    incoming_degree = np.bincount(target, minlength=account_count)
    outgoing_degree = np.bincount(source, minlength=account_count)
    incoming_amount = np.bincount(target, weights=amounts, minlength=account_count)
    outgoing_amount = np.bincount(source, weights=amounts, minlength=account_count)
    if not len(source):
        zeros = np.zeros(account_count, dtype=np.float64)
        return incoming_degree, outgoing_degree, incoming_amount, outgoing_amount, zeros, zeros, zeros

    pair_ids = source.astype(np.int64, copy=False) * account_count + target
    pairs, inverse = np.unique(pair_ids, return_inverse=True)
    pair_source, pair_target = pairs // account_count, pairs % account_count
    unique_out = np.bincount(pair_source, minlength=account_count)
    unique_in = np.bincount(pair_target, minlength=account_count)
    pair_amounts = np.bincount(inverse, weights=amounts)
    probabilities = np.divide(
        pair_amounts,
        incoming_amount[pair_target],
        out=np.zeros_like(pair_amounts),
        where=incoming_amount[pair_target] > 0,
    )
    entropy_terms = np.zeros_like(probabilities)
    positive = probabilities > 0
    entropy_terms[positive] = -probabilities[positive] * np.log2(probabilities[positive])
    entropy = np.bincount(pair_target, weights=entropy_terms, minlength=account_count)
    entropy /= np.log2(np.maximum(incoming_degree, 2))
    entropy[incoming_degree < 2] = 0.0
    return incoming_degree, outgoing_degree, incoming_amount, outgoing_amount, unique_in, unique_out, entropy


def snapshot_features(data: EdgeArrays, as_of, *, windows=WINDOWS):
    names = feature_names(windows)
    active = np.flatnonzero(data.first_seen <= as_of)
    matrix = np.zeros((len(active), len(names)), dtype=np.float32)
    matrix[:, 0] = as_of - data.first_seen[active]
    # First observation is only a lower bound; AMLworld has no account registry.
    column = 2
    for window in windows:
        left = np.searchsorted(data.timestamps, as_of - window, side="right")
        right = np.searchsorted(data.timestamps, as_of, side="right")
        aggregates = _window_aggregates(
            data.source[left:right],
            data.target[left:right],
            data.amounts[left:right],
            data.account_count,
        )
        incoming_degree, outgoing_degree, incoming_amount, outgoing_amount, unique_in, unique_out, entropy = aggregates
        selected = (
            incoming_degree[active],
            outgoing_degree[active],
            np.log1p(incoming_amount[active]),
            np.log1p(outgoing_amount[active]),
            unique_in[active],
            unique_out[active],
            entropy[active],
            np.minimum(incoming_amount[active], outgoing_amount[active]) / np.maximum(incoming_amount[active], 1e-12),
        )
        for values in selected:
            matrix[:, column] = values
            column += 1
    if not np.isfinite(matrix).all() or column != len(names):
        raise ValueError("Full-network feature materialization produced invalid or incomplete rows")
    return active, matrix, names


def future_labels(data: EdgeArrays, as_of, horizon):
    if horizon <= 0:
        raise ValueError("Label horizon must be positive")
    first = np.searchsorted(data.timestamps, as_of, side="right")
    last = np.searchsorted(data.timestamps, as_of + horizon, side="right")
    flagged = np.flatnonzero(data.fraud[first:last]) + first
    labels = np.zeros(data.account_count, dtype=np.uint8)
    if len(flagged):
        nodes = np.unique(np.concatenate((data.source[flagged], data.target[flagged])))
        labels[nodes] = 1
    return labels


def materialize_temporal(
    data, as_of_points, horizon, train_end, val_end, *, windows=WINDOWS, include=("train", "val", "test", "purged")
):
    if not as_of_points or not 0 < train_end < val_end or horizon <= 0:
        raise ValueError("Require snapshots, a positive horizon and ordered temporal split boundaries")
    if not include or not set(include) <= {"train", "val", "test", "purged"}:
        raise ValueError("Requested temporal partitions are invalid")
    parts = {name: {"features": [], "labels": [], "as_of": []} for name in ("train", "val", "test", "purged")}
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
        active, features, _ = snapshot_features(data, as_of, windows=windows)
        labels = future_labels(data, as_of, horizon)[active]
        parts[part]["features"].append(features)
        parts[part]["labels"].append(labels)
        parts[part]["as_of"].append(np.full(len(active), as_of, dtype=np.int64))
    result = {}
    for name, values in parts.items():
        if not values["features"]:
            result[name] = {
                "features": np.empty((0, len(feature_names(windows))), dtype=np.float32),
                "labels": np.empty((0,), dtype=np.uint8),
                "as_of": np.empty((0,), dtype=np.int64),
            }
            continue
        result[name] = {
            "features": np.concatenate(values["features"]),
            "labels": np.concatenate(values["labels"]),
            "as_of": np.concatenate(values["as_of"]),
        }
    required = ("train", "val", "test") if "test" in include else ("train", "val")
    if not all(len(result[name]["labels"]) for name in required):
        raise ValueError("Full-network temporal split has an empty partition")
    return result


def class_balance(splits):
    return {
        name: {"n": int(len(values["labels"])), "positives": int(values["labels"].sum())}
        for name, values in splits.items()
    }


def _schema_hash(currency, horizon, names):
    return schema_hash(currency, horizon, names)


def _manifest(model_directory, source_hash, feature_hash, *, metrics_path=None, previous=None):
    names = ["flow-xgb.ubj", "calibration.skops", "training.json", "policy.json"]
    if metrics_path is not None:
        names.append("evaluation.json")
    files = {name: sha256(model_directory / name) for name in names}
    git_sha = (
        previous["git_sha"] if previous else subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    )
    result = {
        "format_version": 1,
        "artifact_type": "evaluation-only amlworld full-network flow baseline",
        "git_sha": git_sha,
        "git_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], text=True).strip()),
        "timestamp": previous["timestamp"] if previous else datetime.now(UTC).isoformat(),
        "data_hash": source_hash,
        "source_sha256": source_hash,
        "feature_schema_hash": feature_hash,
        "files": files,
        "metrics_file": "evaluation.json" if metrics_path is not None else None,
        "metrics_hash": sha256(metrics_path) if metrics_path is not None else None,
        "model_version": hashlib.sha256(
            canonical_json({name: files[name] for name in ("flow-xgb.ubj", "calibration.skops")})
        ).hexdigest()[:16],
    }
    (model_directory / "manifest.json").write_bytes(canonical_json(result))
    return result


def _verify_model(model_directory, source_hash, feature_hash):
    manifest = json.loads((model_directory / "manifest.json").read_bytes())
    if (
        manifest.get("format_version") != 1
        or manifest.get("source_sha256") != source_hash
        or manifest.get("feature_schema_hash") != feature_hash
        or not {"flow-xgb.ubj", "calibration.skops", "training.json", "policy.json"} <= set(manifest.get("files", {}))
        or set(manifest.get("files", {}))
        - {"flow-xgb.ubj", "calibration.skops", "training.json", "policy.json", "evaluation.json"}
        or manifest.get("data_hash") != source_hash
        or not manifest.get("git_sha")
        or not manifest.get("timestamp")
    ):
        raise ValueError("AMLworld evaluation artifact manifest/data/schema mismatch")
    for name, expected in manifest["files"].items():
        if sha256(model_directory / name) != expected:
            raise ValueError(f"AMLworld evaluation artifact hash mismatch: {name}")
    policy = json.loads((model_directory / "policy.json").read_bytes())
    if (
        policy.get("source_sha256") != source_hash
        or policy.get("feature_schema_hash") != feature_hash
        or policy.get("model_sha256") != manifest["files"].get("flow-xgb.ubj")
        or policy.get("calibration_sha256") != manifest["files"].get("calibration.skops")
    ):
        raise ValueError("AMLworld evaluation policy does not bind the verified artifacts")
    metrics_file = manifest.get("metrics_file")
    if metrics_file is None:
        if manifest.get("metrics_hash") is not None or "evaluation.json" in manifest["files"]:
            raise ValueError("AMLworld evaluation metrics manifest is incomplete")
    elif metrics_file != "evaluation.json" or manifest.get("metrics_hash") != manifest["files"].get(metrics_file):
        raise ValueError("AMLworld evaluation metrics hash mismatch")
    return manifest


def _load_source(path, variant, receipt):
    audit_path = ROOT / "reports" / f"amlworld-full-network-{variant}.json"
    audit = json.loads(audit_path.read_bytes())
    if audit.get("source_sha256") != receipt["sha256"]:
        raise ValueError("Full-network split audit does not match the authorized AMLworld input")
    data = encode_events(iter_amlworld(path), currency="USD")
    if (
        sha256(path) != receipt["sha256"]
        or data.source_rows != audit["transactions"]
        or data.observation_bounds != tuple(audit["observation_bounds"])
        or data.edge_count != audit["currency_transactions"]
        or data.account_count != audit["currency_accounts"]
    ):
        raise ValueError("AMLworld input changed or full-network counts do not match the streaming audit")
    return data, audit


def run_variant(action, path, variant, receipt, model_directory, output, *, horizon=86400):
    if action not in {"train", "eval"}:
        raise ValueError("AMLworld full-network action must be train or eval")
    data, audit = _load_source(path, variant, receipt)
    currency = "USD"
    windows = WINDOWS
    names = feature_names(windows)
    feature_hash = _schema_hash(currency, horizon, names)
    start, end = data.observation_bounds
    train_end, val_end = int(start + (end - start) * 0.6), int(start + (end - start) * 0.8)
    partitions = ("train", "val") if action == "train" else ("train", "val", "test", "purged")
    splits = materialize_temporal(
        data, audit["as_of_points"], horizon, train_end, val_end, windows=windows, include=partitions
    )
    measured_balance = class_balance(splits)
    expected = audit["splits"]["temporal"]["class_balance"]
    if measured_balance != {
        name: expected[name] if name in partitions else {"n": 0, "positives": 0}
        for name in ("train", "val", "test", "purged")
    }:
        raise ValueError("Materialized full-network labels differ from the fixed streaming temporal audit")

    model_directory = Path(model_directory)
    training_path, model_path = model_directory / "training.json", model_directory / "flow-xgb.ubj"
    policy_path = model_directory / "policy.json"
    if action == "train":
        if model_directory.exists() and any(model_directory.iterdir()):
            raise FileExistsError("Train AMLworld models into a new immutable run directory")
        train, validation = splits["train"], splits["val"]
        model = train_xgb(train["features"], train["labels"], validation["features"], validation["labels"])
        val_raw = model.predict_proba(validation["features"])[:, 1]
        calibrator = fit_calibrator(val_raw, validation["labels"])
        val_scores = calibrated_probabilities(calibrator, val_raw)
        threshold = select_threshold(validation["labels"], val_scores, max_fpr=0.001)
        model_directory.mkdir(parents=True, exist_ok=True)
        model.save_model(model_path)
        sio.dump(calibrator, model_directory / "calibration.skops")
        training = {
            "dataset": "amlworld",
            "variant": variant,
            "data_provenance": "synthetic",
            "source_sha256": receipt["sha256"],
            "currency": currency,
            "split": "temporal",
            "label_horizon_seconds": horizon,
            "feature_schema_hash": feature_hash,
            "features": list(names),
            "model": "XGBoost histogram; TRAIN fit; early stopping on VAL PR-AUC",
            "threshold_selection": "VAL only; maximize recall at empirical FPR <= 0.1%",
            "threshold": float(threshold),
            "class_balance": measured_balance,
            "seed": 42,
            "limitations": [
                "USD-only; currencies are not converted or pooled",
                "Flow aggregates cover all USD edges; no raw-edge or node sampling",
                "This is a first-order account-flow baseline, not a GNN or full topological model",
                "AMLworld is simulated transaction data, not bank production ground truth",
            ],
        }
        training_path.write_bytes(canonical_json(training))
        policy_path.write_bytes(
            canonical_json(
                {
                    "threshold": float(threshold),
                    "source_sha256": receipt["sha256"],
                    "feature_schema_hash": feature_hash,
                    "model_sha256": sha256(model_path),
                    "calibration_sha256": sha256(model_directory / "calibration.skops"),
                }
            )
        )
        manifest = _manifest(model_directory, receipt["sha256"], feature_hash)
        return {
            "action": action,
            "variant": variant,
            "passed": True,
            "model_version": manifest["model_version"],
            "training_report": training_path.as_posix(),
            "class_balance": measured_balance,
            "threshold_selected_on": "VAL",
        }

    manifest = _verify_model(model_directory, receipt["sha256"], feature_hash)
    training = json.loads(training_path.read_bytes())
    policy = json.loads(policy_path.read_bytes())
    if training["feature_schema_hash"] != feature_hash or policy["feature_schema_hash"] != feature_hash:
        raise ValueError("AMLworld baseline feature schema changed after training")
    model = xgb.XGBClassifier()
    model.load_model(model_path)
    calibrator = load_skops(model_directory / "calibration.skops")
    test, validation = splits["test"], splits["val"]
    threshold = float(policy["threshold"])
    val_scores = calibrated_probabilities(calibrator, model.predict_proba(validation["features"])[:, 1])
    test_scores = calibrated_probabilities(calibrator, model.predict_proba(test["features"])[:, 1])

    def exposure_days(values):
        points = np.unique(values["as_of"])
        return max(1.0, (int(points[-1]) - int(points[0]) + horizon) / 86400.0)

    validation_metrics = summarize(
        validation["labels"], val_scores, threshold, days=exposure_days(validation), seed=42, resamples=1000
    )
    test_metrics = summarize(test["labels"], test_scores, threshold, days=exposure_days(test), seed=42, resamples=1000)
    report = {
        "metadata": {
            "dataset": "AMLworld",
            "variant": variant,
            "data_provenance": "synthetic",
            "source_sha256": receipt["sha256"],
            "currency": currency,
            "network_scope": "all accounts and all USD edges; no edge sampling",
            "account_count": data.account_count,
            "transaction_count": data.edge_count,
            "source_rows_all_currencies": data.source_rows,
            "as_of_points": audit["as_of_points"],
            "label_horizon_seconds": horizon,
            "split": "fixed purged temporal split; boundaries inherited from audited full file",
            "train_end_exclusive": train_end,
            "validation_end_exclusive": val_end,
            "feature_schema_hash": feature_hash,
            "features": list(names),
            "model": "XGBoost account-flow baseline",
            "threshold_selection": "VAL only; maximize recall at empirical FPR <= 0.1%",
            "threshold": threshold,
            "model_version": manifest["model_version"],
            "train_validation_test_class_balance": measured_balance,
            "entity_split": audit["splits"]["entity"],
            "limitations": training["limitations"]
            + [
                "Only 16 daily as-of snapshots are available in these source files",
                "No independently defined cash-out annotations; time-to-detect is not estimable",
                "Row-bootstrap intervals do not model account/ring dependence",
                "The fixed entity split is not estimable and was not retuned",
                "No GNN, multi-hop, PageRank, clustering or graph-ablation performance is claimed",
            ],
        },
        "models": {
            "xgb_flow": test_metrics,
        },
        "validation": {
            "xgb_flow": validation_metrics,
        },
        "typology": {"status": "not_available", "reason": "Source labels do not provide per-typology annotations"},
        "time_to_detect": {"value": None, "ci95": None, "reason": "No independent cash-out ledger"},
        "cost_curve": [],
    }
    for value in np.linspace(0, 1, 11):
        report["cost_curve"].append(
            {
                "threshold": float(value),
                "what_if_only_not_threshold_selection": True,
                "metrics": summarize(test["labels"], test_scores, float(value), days=exposure_days(test))["metrics"],
            }
        )
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    report_bytes = canonical_json(report)
    metrics_path = model_directory / "evaluation.json"
    if metrics_path.exists() and metrics_path.read_bytes() != report_bytes:
        raise ValueError("Existing evaluation report differs; use a new immutable run id")
    output.write_bytes(report_bytes)
    metrics_path.write_bytes(report_bytes)
    _manifest(model_directory, receipt["sha256"], feature_hash, metrics_path=metrics_path, previous=manifest)
    figures(test["labels"], test_scores, output.parent / "figures", f"amlworld-{variant}-temporal")
    if sha256(path) != receipt["sha256"]:
        raise ValueError("AMLworld source changed during model evaluation")
    print(
        json.dumps(
            {
                "variant": variant,
                "action": action,
                "model_version": manifest["model_version"],
                "test_rows": test_metrics["n"],
                "test_positives": test_metrics["positives"],
                "metrics": test_metrics["metrics"],
            },
            sort_keys=True,
        ),
        flush=True,
    )
    return report
