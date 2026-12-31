import json

import pytest
from test_platform_tools import module


def test_simulator_reproduction_requires_opt_in_preserves_input_and_is_deterministic(tmp_path, monkeypatch):
    reproduce = module("reproduce")
    monkeypatch.setattr(reproduce, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="allow-synthetic"):
        reproduce.simulator_data(allow_synthetic=False)
    path, first = reproduce.simulator_data(allow_synthetic=True)
    _, second = reproduce.simulator_data(allow_synthetic=True)
    assert first == second
    ledger = json.loads(path.with_suffix(".cashouts.json").read_bytes())
    assert ledger["data_hash"] == first["sha256"]
    path.write_text("changed")
    with pytest.raises(FileExistsError):
        reproduce.simulator_data(allow_synthetic=True)
    assert path.read_text() == "changed"


def test_reproduction_rejects_unsafe_run_ids_and_unknown_commands(tmp_path, monkeypatch):
    reproduce = module("reproduce")
    monkeypatch.setattr(reproduce, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="identifier"):
        reproduce.execute("data", "sim", run_id="../escape", allow_synthetic=True)
    with pytest.raises(ValueError, match="Unknown"):
        reproduce.execute("other", "sim")


def test_amlworld_reproduction_routes_both_full_network_variants(tmp_path, monkeypatch):
    reproduce = module("reproduce")
    from eval import amlworld_full, amlworld_gnn

    monkeypatch.setattr(reproduce, "ROOT", tmp_path)
    monkeypatch.setattr(
        reproduce,
        "benchmark_input",
        lambda dataset, variant: (tmp_path / f"{variant}.csv", {"sha256": variant}),
    )
    calls, gnn_calls = [], []

    def run_variant(action, path, variant, receipt, model_directory, output):
        calls.append((action, path.name, variant, receipt["sha256"], model_directory.name, output.name))
        model_directory.mkdir(parents=True, exist_ok=True)
        if action == "eval":
            output.write_text("{}")
        (model_directory / "manifest.json").write_text("{}")
        return {"action": action, "variant": variant, "passed": True}

    monkeypatch.setattr(amlworld_full, "run_variant", run_variant)

    def run_gnn(action, path, variant, receipt, model_directory, output, baseline_report, *, epochs):
        gnn_calls.append((action, path.name, variant, model_directory.name, output.name, baseline_report.name, epochs))
        model_directory.mkdir(parents=True, exist_ok=True)
        if action == "eval":
            output.write_text("{}")
        (model_directory / "manifest.json").write_text("{}")
        return {"action": action, "variant": variant, "passed": True}

    monkeypatch.setattr(amlworld_gnn, "run_variant", run_gnn)
    result = reproduce.execute("train", "amlworld", run_id="baseline")
    assert result["passed"] is True
    assert [call[2] for call in calls] == ["HI-Small", "LI-Small"]
    assert all(call[0] == "train" for call in calls)
    assert [call[2] for call in gnn_calls] == ["HI-Small", "LI-Small"]
    assert all(call[0] == "train" and call[-1] == 30 for call in gnn_calls)
    assert (tmp_path / "reports/runs/baseline/train-amlworld.json").is_file()
    assert all(
        (tmp_path / "reports/runs/baseline" / f"manifest-amlworld-{variant}.json").is_file()
        for variant in ("HI-Small", "LI-Small")
    )
    assert all(
        (tmp_path / "reports/runs/baseline" / f"manifest-amlworld-{variant}-gnn.json").is_file()
        for variant in ("HI-Small", "LI-Small")
    )

    audit = module("audit_amlworld_network")
    for variant in ("HI-Small", "LI-Small"):
        path = tmp_path / f"{variant}.csv"
        path.write_text(
            "Timestamp,From Bank,Account,To Bank,Account,Amount Received,Receiving Currency,Amount Paid,Payment Currency,Payment Format,Is Laundering\n"
            "2022/09/01 00:00,1,a,2,b,10,US Dollar,10,US Dollar,ACH,0\n"
            "2022/09/02 04:00,1,a,2,b,20,US Dollar,20,US Dollar,ACH,1\n"
            "2022/09/04 05:00,1,c,2,d,30,US Dollar,30,US Dollar,ACH,0\n"
        )
        audit.audit_variant(
            path, variant, {"sha256": reproduce.sha256(path)}, tmp_path / "reports", verify_entity=False
        )

    def source(dataset, variant):
        path = tmp_path / f"{variant}.csv"
        return path, {"sha256": reproduce.sha256(path)}

    monkeypatch.setattr(reproduce, "benchmark_input", source)
    assert reproduce.execute("eval", "amlworld", run_id="baseline")["passed"]
    run = tmp_path / "reports/runs/baseline"
    summary = json.loads((run / "eval-amlworld.json").read_bytes())
    for variant in ("HI-Small", "LI-Small"):
        name = f"metrics-amlworld-{variant}-entity.json"
        assert (run / name).read_bytes() == (tmp_path / "reports" / name).read_bytes()
        report = json.loads((run / name).read_bytes())
        assert summary["entity_splits"][variant] == report
        assert report["status"] == "not_estimable" and report["performance"] is None
        assert report["components_by_positive_row_count"] == {"0": 1, "2": 1}
        render = module("render_readme_metrics")
        frozen = json.loads((tmp_path / "reports" / f"amlworld-full-network-{variant}.json").read_bytes())
        assert "Not estimable" in render.entity_row(report, frozen, variant)
        with pytest.raises(ValueError, match="frozen AMLworld"):
            render.entity_row(dict(report, performance=0), frozen, variant)
        with pytest.raises(ValueError, match="component support"):
            render.entity_row(dict(report, positive_support_upper_bound=3), frozen, variant)


def test_benchmark_reproduction_verifies_data_and_supplier_metadata(tmp_path, monkeypatch):
    reproduce = module("reproduce")
    monkeypatch.setattr(reproduce, "ROOT", tmp_path)
    path = tmp_path / "data/raw/paysim" / reproduce.DATASETS["paysim"][1]["default"]
    path.parent.mkdir(parents=True)
    path.write_text("fixture")
    metadata = path.parent / "default-supplier-metadata.json"
    metadata.write_text("{}")
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "data-paysim-default.json").write_text(
        json.dumps({"sha256": reproduce.sha256(path), "supplier_metadata_sha256": reproduce.sha256(metadata)})
    )
    assert reproduce.benchmark_input("paysim", "default")[0] == path
    metadata.write_text("changed")
    with pytest.raises(ValueError, match="metadata"):
        reproduce.benchmark_input("paysim", "default")
    path.write_text("changed")
    with pytest.raises(ValueError, match="hash mismatch"):
        reproduce.benchmark_input("paysim", "default")
