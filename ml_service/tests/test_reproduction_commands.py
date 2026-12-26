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
        model_directory.mkdir(parents=True)
        (model_directory / "manifest.json").write_text("{}")
        return {"action": action, "variant": variant, "passed": True}

    monkeypatch.setattr(amlworld_full, "run_variant", run_variant)

    def run_gnn(action, path, variant, receipt, model_directory, output, baseline_report, *, epochs):
        gnn_calls.append((action, path.name, variant, model_directory.name, output.name, baseline_report.name, epochs))
        model_directory.mkdir(parents=True)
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
