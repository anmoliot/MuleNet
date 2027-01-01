"""Run actual-network Testcontainers latency measurements with uncertainty."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RATES = {"http": {"steady": 5, "burst": 20}, "kafka_to_sse": {"steady": 2, "burst": 8}}


def scheduled_load(load, rate):
    """Reconstruct scheduled-to-completion latency, including every late dispatch."""
    samples = load["samples"]
    if load["requests"] != 100 or len(samples) != 100 or load["offered_per_second"] != rate:
        raise ValueError("Incomplete arrival schedule or unexpected offered rate")
    durations, delays = [], []
    for i, sample in enumerate(samples):
        due, dispatched, end = (sample[k] for k in ("scheduledNs", "dispatchedNs", "completedNs"))
        if (
            not all(type(t) is int for t in (due, dispatched, end))
            or due != i * 1_000_000_000 // rate
            or not due <= dispatched < end
        ):
            raise ValueError("Invalid monotonic arrival ledger")
        durations.append((end - due) / 1e6)
        delays.append((dispatched - due) / 1e6)
    return dict(
        load,
        durations_ms=durations,
        dispatch_delay_ms=delays,
        elapsed_seconds=max(s["completedNs"] for s in samples) / 1e9,
    )


def summarize_load(load, *, resamples=1000, seed=42):
    values = np.asarray(load["durations_ms"], dtype=np.float64)
    if values.ndim != 1 or len(values) < 100 or len(values) != load["requests"]:
        raise ValueError("Require at least 100 individual, aligned request measurements")
    if not np.isfinite(values).all() or np.any(values <= 0) or load["degraded_decisions"] != 0:
        raise ValueError("Reject nonfinite timings, failed requests or degraded-path benchmarks")
    if (
        resamples < 1000
        or load.get("concurrency", load.get("offered_per_second", 0)) < 1
        or load["elapsed_seconds"] <= 0
    ):
        raise ValueError("Invalid load exposure or bootstrap configuration")
    rng = np.random.default_rng(seed)
    draws = rng.choice(values, size=(resamples, len(values)), replace=True)
    quantiles = {}
    for percentile in (50, 95, 99):
        distribution = np.percentile(draws, percentile, axis=1)
        quantiles[f"p{percentile}_ms"] = {
            "value": float(np.percentile(values, percentile)),
            "ci95": [float(v) for v in np.percentile(distribution, [2.5, 97.5])],
        }
    return dict(
        load,
        quantiles=quantiles,
        completed_per_second=len(values) / load["elapsed_seconds"],
        bootstrap={
            "resamples": resamples,
            "seed": seed,
            "method": "IID request bootstrap",
            "limitation": "Requests share a host, account and service state; intervals do not model deployment or temporal dependence",
        },
    )


def run_pipeline(*, allow_synthetic, wsl, output, model="tabular_graph", open_loop=False):
    if not allow_synthetic:
        raise ValueError("Pipeline benchmark requires explicit --allow-synthetic")
    if model not in {"tabular_graph", "gnn"}:
        raise ValueError("Unsupported benchmark model")
    suffix = ("-gnn" if model == "gnn" else "") + ("-open" if open_loop else "")
    raw = ROOT / f".tools/pipeline{suffix}-latency-raw.json"
    receipt = ROOT / f"reports/pipeline{suffix}-bench-tests.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {
                "status": "failed",
                "metrics": None,
                "model": model,
                "data_provenance": "synthetic",
                "reason": "No validated real-network measurements from this invocation",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    raw.unlink(missing_ok=True)
    command = [
        sys.executable,
        str(ROOT / "scripts/record_maven_tests.py"),
        "--tests",
        "PlatformLatencyTest,ReviewPolicyTest",
        "--out",
        str(receipt),
    ]
    if wsl:
        command.append("--wsl")
    arrivals = "open" if open_loop else "closed"
    env = dict(os.environ, MULENET_BENCH_MODEL=model, MULENET_BENCH_ARRIVALS=arrivals)
    execution = subprocess.run(command, cwd=ROOT, check=False, env=env)
    if execution.returncode or not raw.exists():
        raise RuntimeError(f"Pipeline benchmark failed; inspect {receipt.name} and .tools/platform-test.log")
    measurement = json.loads(raw.read_bytes())
    selection = "isolated_test_override" if model == "gnn" else "bundle_default"
    if (
        measurement["data_provenance"] != "synthetic"
        or measurement.get("arrivals", "closed") != arrivals
        or measurement["model"] != model
        or measurement["selection"] != selection
    ):
        raise ValueError("Unexpected benchmark provenance or model path")
    for surface in ("http", "kafka_to_sse"):
        for load, concurrency in (("steady", 1), ("burst", 8)):
            record = measurement[surface][load]
            if surface == "kafka_to_sse" and record["decisions_per_transaction"] != 2:
                raise ValueError("Incomplete benchmark workload")
            if open_loop:
                measurement[surface][load] = scheduled_load(record, RATES[surface][load])
            elif record["concurrency"] != concurrency:
                raise ValueError("Incomplete benchmark workload")
        measurement[surface] = {load: summarize_load(measurement[surface][load]) for load in ("steady", "burst")}
    report = dict(
        measurement,
        status="measured",
        raw_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
        test_receipt_sha256=hashlib.sha256(receipt.read_bytes()).hexdigest(),
        latency_clock="Client process monotonic clock, individual requests; no batch-duration division",
        production_approved=False,
        gnn_path="isolated synthetic probe; not model promotion"
        if model == "gnn"
        else "not measured: not the selected candidate path",
        limitations=[
            "Fixed scheduled arrivals include client dispatch delay; short waves do not establish sustainable throughput"
            if open_loop
            else "Closed-loop fixed concurrency; worker queue wait is outside request timing; no open-loop capacity claim",
            "Synthetic hot-account workload; a single-node local stack, not production capacity",
            "Warmups omitted from quantiles; initial service startup excluded",
            "Kafka starts at scheduled arrival, including client preparation and broker acknowledgment"
            if open_loop
            else "Kafka starts before producer send, not after broker acknowledgment",
            "SSE includes network serialization and receipt of both account decisions",
            "Failed/degraded runs fail the benchmark rather than being dropped from percentiles",
        ],
    )
    output.write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                surface: {load: measurement[surface][load]["quantiles"] for load in ("steady", "burst")}
                for surface in ("http", "kafka_to_sse")
            },
            sort_keys=True,
        )
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-synthetic", action="store_true")
    parser.add_argument("--wsl", action="store_true")
    parser.add_argument("--open-loop", action="store_true", help="Schedule arrivals independently of completions")
    parser.add_argument("--model", choices=("tabular_graph", "gnn"), default="tabular_graph")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        suffix = ("-gnn" if args.model == "gnn" else "") + ("-open" if args.open_loop else "")
        filename = f"latency-pipeline{suffix}.json"
        run_pipeline(
            allow_synthetic=args.allow_synthetic,
            wsl=args.wsl,
            output=args.out or ROOT / "reports" / filename,
            model=args.model,
            open_loop=args.open_loop,
        )
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f"Benchmark refused: {exc}\n")


if __name__ == "__main__":
    main()
