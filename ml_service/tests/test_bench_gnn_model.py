import pytest

from scripts.bench_gnn_model import summarize_attempts


def test_summary_keeps_capacity_rejections_out_of_success_percentiles():
    attempts = [
        {"status": "success", "duration_ms": 10.0, "error": None},
        {"status": "rejected", "duration_ms": 0.1, "error": "TimeoutError: GNN capacity occupied"},
        {"status": "success", "duration_ms": 20.0, "error": None},
    ]

    result = summarize_attempts(attempts, requests=3, concurrency=8, elapsed_seconds=2.0)

    assert result["successful_requests"] == 2
    assert result["rejected_requests"] == 1
    assert result["rejection_rate"] == pytest.approx(1 / 3)
    assert result["successful_latency_ms"]["p50_ms"] == pytest.approx(15.0)
    assert result["rejected_latency_ms"]["p50_ms"] == pytest.approx(0.1)
    assert result["rejection_reasons"] == {"TimeoutError: GNN capacity occupied": 1}


def test_summary_refuses_missing_measurements():
    with pytest.raises(ValueError, match="one duration"):
        summarize_attempts([], requests=1, concurrency=1, elapsed_seconds=1.0)


def test_summary_refuses_zero_exposure():
    with pytest.raises(ValueError, match="positive exposure"):
        summarize_attempts(
            [{"status": "success", "duration_ms": 1.0, "error": None}],
            requests=1,
            concurrency=1,
            elapsed_seconds=0.0,
        )
