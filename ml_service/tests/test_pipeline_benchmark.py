import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_platform_tools import module


def load():
    return {
        "durations_ms": [float(i + 1) for i in range(100)],
        "requests": 100,
        "elapsed_seconds": 2.0,
        "concurrency": 1,
        "degraded_decisions": 0,
    }


def test_pipeline_quantiles_use_individual_timings_with_reproducible_intervals():
    benchmark = module("bench_pipeline")
    first = benchmark.summarize_load(load())
    assert first == benchmark.summarize_load(load())
    assert first["quantiles"]["p50_ms"]["value"] == 50.5
    assert first["quantiles"]["p99_ms"]["value"] == pytest.approx(99.01)
    assert first["completed_per_second"] == 50
    for value in first["quantiles"].values():
        assert value["ci95"][0] <= value["value"] <= value["ci95"][1]


def scheduled():
    return {
        "requests": 100,
        "offered_per_second": 5,
        "degraded_decisions": 0,
        "samples": [
            {"scheduledNs": t, "dispatchedNs": t + 7_000_000, "completedNs": t + 10_000_000}
            for t in range(0, 20_000_000_000, 200_000_000)
        ],
    }


def test_open_loop_includes_dispatch_lag_and_waits_for_last_completion():
    benchmark = module("bench_pipeline")
    ledger = scheduled()
    ledger["samples"][0]["completedNs"] = 21_000_000_000
    result = benchmark.summarize_load(benchmark.scheduled_load(ledger, 5))
    assert result["dispatch_delay_ms"] == [7.0] * 100
    assert result["durations_ms"][0] == 21000
    assert result["quantiles"]["p50_ms"]["value"] == 10
    assert result["elapsed_seconds"] == 21
    assert result["completed_per_second"] == pytest.approx(100 / 21)


def test_scheduled_load_rejects_lost_shifted_early_or_incomplete_arrivals():
    benchmark = module("bench_pipeline")
    for key, value in (("scheduledNs", 0), ("dispatchedNs", 1), ("completedNs", 2), ("completedNs", float("inf"))):
        ledger = scheduled()
        ledger["samples"][1][key] = value
        with pytest.raises(ValueError, match="monotonic"):
            benchmark.scheduled_load(ledger, 5)
    with pytest.raises(ValueError, match="schedule"):
        benchmark.scheduled_load(scheduled(), 20)
    ledger = scheduled()
    ledger["samples"].pop()
    with pytest.raises(ValueError, match="schedule"):
        benchmark.scheduled_load(ledger, 5)


@pytest.mark.parametrize(
    ("suffix", "model", "directory"),
    [
        ("-gnn", "gnn", "phase3-gnn-network"),
        ("-open", "tabular_graph", "phase3-open-loop"),
        ("-gnn-open", "gnn", "phase3-open-loop"),
    ],
)
def test_published_report_matches_raw_samples_and_passing_receipt(suffix, model, directory):
    benchmark = module("bench_pipeline")
    reports = Path(__file__).resolve().parents[2] / "reports"
    archive = reports / "runs" / directory
    published = json.loads((reports / f"latency-pipeline{suffix}.json").read_bytes())
    raw = (archive / f"pipeline{suffix}-latency-raw.json").read_bytes()
    receipt = (archive / f"pipeline{suffix}-bench-tests.json").read_bytes()
    assert published["raw_sha256"] == hashlib.sha256(raw).hexdigest()
    assert published["test_receipt_sha256"] == hashlib.sha256(receipt).hexdigest()
    execution = json.loads(receipt)
    assert execution["source_unchanged_during_run"] and execution["exit_code"] == 0
    assert execution["failed"] == execution["skipped"] == 0
    assert any(c["class"].endswith(".PlatformLatencyTest") and c["status"] == "passed" for c in execution["cases"])
    data = json.loads(raw)
    assert data["model"] == published["model"] == model
    selection = "isolated_test_override" if model == "gnn" else "bundle_default"
    assert data["selection"] == published["selection"] == selection
    assert data["data_provenance"] == published["data_provenance"] == "synthetic"
    for key in ("model_version", "feature_schema_hash", "ml_image_id"):
        assert published[key] == data[key]
    for surface in ("http", "kafka_to_sse"):
        for mode in ("steady", "burst"):
            sample = data[surface][mode]
            result = published[surface][mode]
            if suffix.endswith("-open"):
                assert data["arrivals"] == published["arrivals"] == "open"
                sample = benchmark.scheduled_load(sample, benchmark.RATES[surface][mode])
            assert all(result[key] == value for key, value in sample.items())
            expected = benchmark.summarize_load(sample)
            assert result["bootstrap"] == expected["bootstrap"]
            for key, metric in expected["quantiles"].items():
                for field in ("value", "ci95"):
                    assert result["quantiles"][key][field] == pytest.approx(metric[field], rel=1e-12)


def test_pipeline_rejects_degraded_missing_nonfinite_or_small_samples():
    benchmark = module("bench_pipeline")
    for bad in (
        load() | {"degraded_decisions": 1},
        load() | {"durations_ms": [1.0]},
        load() | {"durations_ms": [float("nan")] * 100},
        load() | {"elapsed_seconds": 0},
    ):
        with pytest.raises(ValueError):
            benchmark.summarize_load(bad)


def test_pipeline_requires_opt_in_and_does_not_reuse_old_measurements(tmp_path, monkeypatch):
    benchmark = module("bench_pipeline")
    monkeypatch.setattr(benchmark, "ROOT", tmp_path)
    output = tmp_path / "reports/latency.json"
    with pytest.raises(ValueError, match="allow-synthetic"):
        benchmark.run_pipeline(allow_synthetic=False, wsl=False, output=output)
    raw = tmp_path / ".tools/pipeline-latency-raw.json"
    raw.parent.mkdir()
    raw.write_text('{"stale":true}')
    monkeypatch.setattr(benchmark.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=1))
    with pytest.raises(RuntimeError, match="benchmark failed"):
        benchmark.run_pipeline(allow_synthetic=True, wsl=False, output=output)
    assert not raw.exists()
    assert json.loads(output.read_bytes())["metrics"] is None


def test_scheduled_probe_refuses_closed_loop_evidence(tmp_path, monkeypatch):
    benchmark = module("bench_pipeline")
    monkeypatch.setattr(benchmark, "ROOT", tmp_path)
    raw = tmp_path / ".tools/pipeline-open-latency-raw.json"
    raw.parent.mkdir()
    output = tmp_path / "scheduled.json"

    def run(command, *, env, **kwargs):
        assert env["MULENET_BENCH_ARRIVALS"] == "open"
        assert command[-1].endswith("pipeline-open-bench-tests.json")
        raw.write_text(json.dumps({"data_provenance": "synthetic", "arrivals": "closed"}))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(benchmark.subprocess, "run", run)
    with pytest.raises(ValueError, match="provenance"):
        benchmark.run_pipeline(allow_synthetic=True, wsl=False, output=output, open_loop=True)
    assert json.loads(output.read_bytes())["metrics"] is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("model", "tabular_graph"),
        ("selection", "bundle_default"),
        ("decisions_per_transaction", 1),
        ("concurrency", 1),
        ("degraded_decisions", 1),
    ],
)
def test_neural_pipeline_refuses_mislabeled_or_incomplete_evidence(tmp_path, monkeypatch, field, value):
    benchmark = module("bench_pipeline")
    monkeypatch.setattr(benchmark, "ROOT", tmp_path)
    raw = tmp_path / ".tools/pipeline-gnn-latency-raw.json"
    raw.parent.mkdir()
    output = tmp_path / "gnn.json"
    output.write_text('{"status":"measured"}')

    def run(command, *, env, **kwargs):
        assert env["MULENET_BENCH_MODEL"] == "gnn"
        assert command[-1].endswith("pipeline-gnn-bench-tests.json")
        payload = {
            "data_provenance": "synthetic",
            "model": "gnn",
            "selection": "isolated_test_override",
            "http": {"steady": load(), "burst": load() | {"concurrency": 8}},
            "kafka_to_sse": {
                "steady": load() | {"decisions_per_transaction": 2},
                "burst": load() | {"concurrency": 8, "decisions_per_transaction": 2},
            },
        }
        target = payload if field in ("model", "selection") else payload["kafka_to_sse"]["burst"]
        target[field] = value
        raw.write_text(json.dumps(payload))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(benchmark.subprocess, "run", run)
    with pytest.raises(ValueError):
        benchmark.run_pipeline(allow_synthetic=True, wsl=False, output=output, model="gnn")
    assert json.loads(output.read_bytes())["status"] == "failed"
