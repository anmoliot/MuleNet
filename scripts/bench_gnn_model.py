"""Measure per-request GNN worker latency and bounded-capacity refusals."""

import argparse
import hashlib
import json
import platform
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml_service"))

from gnn_deadline import GnnDeadline
from mulenet_core.artifacts import sha256
from mulenet_core.features import extract_features
from mulenet_core.io import read_dataset
from mulenet_core.labels import Example
from mulenet_core.models import ModelBundle
from training.train_gnn import snapshot_graph


def percentile_summary(values):
    if not values:
        return None
    return {f"p{p}_ms": float(np.percentile(values, p)) for p in (50, 95, 99)}


def summarize_attempts(attempts, requests, concurrency, elapsed_seconds):
    if len(attempts) != requests or elapsed_seconds <= 0:
        raise ValueError("Every attempted request must have one duration and positive exposure time")
    success = [item["duration_ms"] for item in attempts if item["status"] == "success"]
    rejected = [item["duration_ms"] for item in attempts if item["status"] != "success"]
    reasons = Counter(item["error"] for item in attempts if item["status"] != "success")
    return {
        "requests": requests,
        "concurrency": concurrency,
        "successful_requests": len(success),
        "rejected_requests": len(rejected),
        "rejection_rate": len(rejected) / requests,
        "successful_latency_ms": percentile_summary(success),
        "rejected_latency_ms": percentile_summary(rejected),
        "successful_per_second": len(success) / elapsed_seconds,
        "attempts_per_second": requests / elapsed_seconds,
        "elapsed_seconds": elapsed_seconds,
        "rejection_reasons": dict(sorted(reasons.items())),
        "attempts": attempts,
    }


def measure(runner, graph, requests, concurrency):
    def sample(_):
        started = time.perf_counter_ns()
        try:
            output = runner.predict(graph)
            if not np.isfinite(output).all():
                raise ValueError("GNN returned a nonfinite score")
            status, error = "success", None
        except Exception as exc:
            status, error = "rejected", f"{type(exc).__name__}: {exc}"
        return {"status": status, "duration_ms": (time.perf_counter_ns() - started) / 1_000_000, "error": error}

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        attempts = list(pool.map(sample, range(requests)))
    elapsed = time.perf_counter() - started
    return summarize_attempts(attempts, requests, concurrency, elapsed)


def build_graph(data, bundle):
    if not data.transactions or not data.accounts:
        raise ValueError("GNN latency fixture requires transactions and account registry rows")
    as_of = max(event.ts for event in data.transactions)
    account_id = data.accounts[0].account_id
    account_registry = {account.account_id: account for account in data.accounts}
    features = extract_features(data.transactions, account_id, as_of, bundle.config, account_registry)
    row = Example(account_id, as_of, as_of, 0, features, (), ())
    graph = snapshot_graph(data.transactions, [row], bundle.config, data.accounts)
    from torch_geometric.utils import k_hop_subgraph

    account_index = graph.account_ids.index(account_id)
    nodes, edges, mapping, edge_mask = k_hop_subgraph(account_index, 3, graph.edge_index, relabel_nodes=True)
    graph.x = graph.x[nodes]
    graph.edge_attr = graph.edge_attr[edge_mask]
    graph.edge_index = edges
    return graph, account_id, as_of, int(mapping[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--allow-synthetic", action="store_true")
    parser.add_argument("--timeout-seconds", type=float, default=0.2)
    parser.add_argument("--out", type=Path, default=ROOT / "reports/latency-gnn.json")
    args = parser.parse_args()
    if args.requests < 100 or args.timeout_seconds <= 0:
        parser.error("Require at least 100 requests and a positive GNN deadline")
    bundle = ModelBundle(args.models, allow_synthetic=args.allow_synthetic)
    data = read_dataset(args.data, allow_synthetic=args.allow_synthetic)
    if data.data_provenance != bundle.training["data_provenance"]:
        parser.error("Data and model provenance differ")
    graph, account_id, as_of, target_index = build_graph(data, bundle)
    runner = GnnDeadline(bundle.directory / "gnn.ts", timeout_seconds=args.timeout_seconds)
    try:
        if not runner.ready.wait(timeout=30):
            raise RuntimeError("GNN worker did not become ready")
        warmup = []
        for _ in range(10):
            values = runner.predict(graph)
            if not np.isfinite(values).all() or target_index >= len(values):
                raise ValueError("GNN warmup returned an invalid target score")
            warmup.append(float(values[target_index]))
        steady = measure(runner, graph, args.requests, 1)
        burst = measure(runner, graph, args.requests, 8)
    finally:
        runner.close()
    if steady["rejected_requests"]:
        raise RuntimeError("Steady GNN requests were rejected; inspect the generated diagnostics before acceptance")
    report = {
        "status": "measured",
        "data_provenance": data.data_provenance,
        "model_version": bundle.manifest["model_version"],
        "model_manifest_sha256": sha256(bundle.directory / "manifest.json"),
        "model_artifact_sha256": sha256(bundle.directory / "gnn.ts"),
        "data_sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(),
        "benchmark_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "feature_schema_hash": bundle.manifest["feature_schema_hash"],
        "query": {"account_id": account_id, "as_of": as_of},
        "graph": {
            "nodes": int(graph.x.shape[0]),
            "directed_edges": int(graph.edge_index.shape[1]),
            "target_index": target_index,
        },
        "deadline_seconds": args.timeout_seconds,
        "warmup_requests": len(warmup),
        "steady": steady,
        "burst": burst,
        "identity": {
            "runtime": platform.python_version(),
            "platform": platform.platform(),
            "model": "edge-aware GATv2 TorchScript through GnnDeadline worker",
            "boundary": "3-hop ego-graph worker request including process IPC and hard deadline; feature materialization, Redis, HTTP, Kafka, policy and SSE excluded",
        },
        "limitations": [
            "Explicit local synthetic fixture; not AMLworld effectiveness or production traffic",
            "Closed-loop concurrency 1 and 8 on one host; no open-loop capacity or SLO claim",
            "The worker admits one inference at a time; burst rejections are reported and not dropped",
            "Successful latency percentiles use successful requests only; rejected attempts have a separate distribution",
            "The model bundle and data source hashes bind this result; local host timing is not portable across runtimes",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": report["status"],
                "steady": {key: value for key, value in steady.items() if key != "attempts"},
                "burst": {key: value for key, value in burst.items() if key != "attempts"},
                "report": args.out.as_posix(),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
