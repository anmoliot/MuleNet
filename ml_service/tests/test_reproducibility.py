import copy
import hashlib
import json

import pytest
from test_platform_tools import module


def test_golden_comparison_rejects_missing_nonfinite_type_and_metric_drift():
    compare = module("eval_smoke").differences
    expected = {"metric": {"value": 0.5, "ci95": [0.4, 0.6]}, "status": True}
    assert not compare(expected, expected)
    assert not compare(0.5, 0.5000001)
    assert compare(expected, {"status": True})
    assert compare(0.5, float("nan"))
    assert compare(float("inf"), float("inf"))
    assert compare(0.5, 0.6)
    assert compare(True, 1)
    assert compare([1], [1, 2])
    assert compare({"m": 0.5}, {"m": 0.6}) == ["root.m: 0.6 != 0.5"]


def test_platform_bound_comparison_has_no_calibration_tolerance_escape():
    compare = module("eval_smoke").differences
    expected = {"metrics": {"brier": {"value": 0.063}, "ece": {"value": 0.03}, "roc_auc": 0.9}}
    within = {"metrics": {"brier": {"value": 0.0639}, "ece": {"value": 0.0329}, "roc_auc": 0.9}}
    outside = {"metrics": {"brier": {"value": 0.0641}, "ece": {"value": 0.0331}, "roc_auc": 0.9001}}
    assert len(compare(expected, within)) == 2
    failures = compare(expected, outside)
    assert len(failures) == 3
    assert any("metrics.roc_auc" in failure for failure in failures)


def recorded_pair(tmp_path):
    paths = [tmp_path / "reports/runs" / f"record-{index}.json" for index in range(2)]
    report = {
        "environment": {"platform": "linux", "architecture": "x86_64", "python": "test", "packages": {}},
        "recipe_sources": {"code.py": "digest"},
        "measurement": {"metrics": {"roc_auc": 0.5}},
        "comparison_status": "recorded_not_compared",
        "passed": False,
        "source_unchanged_during_run": True,
    }
    for index, path in enumerate(paths):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(report, execution_id=f"run-{index}")))
    return paths, report


def test_platform_reference_requires_two_bit_identical_independent_runs(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(module("eval_smoke").ROOT / "scripts"))
    recorder = module("record_smoke_golden")
    paths, report = recorded_pair(tmp_path)
    reference = recorder.record(paths, tmp_path)
    assert reference["measurement"] == report["measurement"]
    assert len(reference["evidence"]) == 2
    with pytest.raises(ValueError, match="distinct"):
        recorder.record([paths[0], paths[0]], tmp_path)
    changed = json.loads(paths[1].read_bytes())
    changed["measurement"]["metrics"]["roc_auc"] += 1e-9
    paths[1].write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="exactly match"):
        recorder.record(paths, tmp_path)


def test_reference_rejects_changed_environment_recipe_digest_status_and_escape(tmp_path, monkeypatch):
    smoke = module("eval_smoke")
    monkeypatch.syspath_prepend(str(smoke.ROOT / "scripts"))
    paths, report = recorded_pair(tmp_path)
    reference = module("record_smoke_golden").record(paths, tmp_path)

    def validate(value, env=report["environment"], recipe=report["recipe_sources"]):
        smoke.validate_golden(value, env, recipe, tmp_path)

    with pytest.raises(ValueError, match="environment"):
        validate(reference, env={"platform": "windows"})
    with pytest.raises(ValueError, match="recipe"):
        validate(reference, recipe={"code.py": "new"})
    changed = copy.deepcopy(reference)
    changed["evidence"][0]["path"] = "../escape.json"
    with pytest.raises(ValueError, match="retained"):
        validate(changed)
    paths[0].write_text(paths[0].read_text() + " ")
    with pytest.raises(ValueError, match="digest mismatch"):
        validate(reference)
    changed = json.loads(paths[0].read_bytes())
    changed["passed"] = True
    paths[0].write_text(json.dumps(changed))
    reference["evidence"][0]["sha256"] = hashlib.sha256(paths[0].read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="exactly match"):
        validate(reference)
    with pytest.raises(ValueError, match="no cross-platform fallback"):
        smoke.golden_path({"platform": "darwin", "architecture": "arm64"}, tmp_path)


def test_recipe_hash_is_line_ending_independent_but_detects_changes(tmp_path):
    smoke = module("eval_smoke")
    for name in ("pyproject.toml", "uv.lock", ".python-version", "scripts/eval_smoke.py"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"line1\r\nline2\r\n")
    before = smoke.recipe_sources(tmp_path)
    (tmp_path / "pyproject.toml").write_bytes(b"line1\nline2\n")
    assert smoke.recipe_sources(tmp_path) == before
    (tmp_path / "pyproject.toml").write_bytes(b"changed\n")
    assert smoke.recipe_sources(tmp_path) != before


def test_smoke_requires_explicit_synthetic_opt_in(tmp_path):
    with pytest.raises(ValueError, match="allow-synthetic"):
        module("eval_smoke").run(tmp_path, allow_synthetic=False)


def test_clean_checkout_command_is_complete_and_cannot_substitute_demo_for_benchmark():
    acceptance = module("accept_clean_checkout")
    with pytest.raises(ValueError, match="allow-synthetic"):
        acceptance.command("sim", "fixture", 2, False)
    with pytest.raises(ValueError, match="never a benchmark fallback"):
        acceptance.command("amlworld", "fixture", 2, True)
    with pytest.raises(ValueError, match="plain identifier"):
        acceptance.command("sim", "../escape", 2, True)
    invocation = acceptance.command("sim", "fixture", 2, True)
    assert invocation[-7:] == ["setup", "data", "train", "eval", "bench", "test", "lint"]
    assert "ALLOW_SYNTHETIC=1" in invocation


def test_clean_checkout_refuses_dirty_source_before_execution(tmp_path, monkeypatch):
    acceptance = module("accept_clean_checkout")
    monkeypatch.setattr(acceptance.subprocess, "check_output", lambda *args, **kwargs: " M changed.py\n")
    with pytest.raises(ValueError, match="clean initial checkout"):
        acceptance.require_clean(tmp_path)


def test_clean_checkout_requires_fresh_image_model_and_no_inherited_overrides(tmp_path, monkeypatch):
    acceptance = module("accept_clean_checkout")
    monkeypatch.setattr(acceptance, "ROOT", tmp_path)
    monkeypatch.setattr(acceptance, "image_id", lambda image: "")
    expected = acceptance.provisioning("fixture", {})
    assert expected == {
        "image": "mulenet/ml:test-fixture",
        "model": "artifacts/fixture-sim-temporal",
        "application_image_preexisting": False,
    }
    for name in ("MULENET_TEST_MODEL_DIR", "MULENET_ML_TEST_IMAGE"):
        with pytest.raises(ValueError, match="inherited provisioning overrides"):
            acceptance.provisioning("fixture", {name: "unrelated"})
    model = tmp_path / expected["model"]
    model.mkdir(parents=True)
    with pytest.raises(FileExistsError, match="model already exists"):
        acceptance.provisioning("fixture", {})
    monkeypatch.setattr(acceptance, "image_id", lambda image: "sha256:prebuilt")
    with pytest.raises(FileExistsError, match="image already exists"):
        acceptance.provisioning("another", {})


def test_clean_checkout_requires_the_actual_make_built_image_smoke(tmp_path, monkeypatch):
    acceptance = module("accept_clean_checkout")
    monkeypatch.setattr(acceptance, "ROOT", tmp_path)
    monkeypatch.setattr(acceptance, "image_id", lambda image: "image")
    expected = {"image": "mulenet/ml:test-fixture", "model": "artifacts/fixture-sim-temporal"}
    manifest = tmp_path / expected["model"] / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("{}")
    receipt = tmp_path / "reports/runs/fixture/ml-image.json"
    receipt.parent.mkdir(parents=True)
    smoke = {"pass": True, "image": expected["image"], "image_id": "image", "source_unchanged_during_run": True}
    receipt.write_text(json.dumps(smoke))
    assert acceptance.verify_provisioning("fixture", expected)["verified"] is True
    for key, value in (
        ("pass", False),
        ("image_id", "stale"),
        ("image", "other"),
        ("source_unchanged_during_run", False),
    ):
        receipt.write_text(json.dumps(dict(smoke, **{key: value})))
        with pytest.raises(ValueError, match="did not provision"):
            acceptance.verify_provisioning("fixture", expected)
    receipt.write_text(json.dumps(smoke))
    manifest.unlink()
    with pytest.raises(ValueError, match="did not provision"):
        acceptance.verify_provisioning("fixture", expected)


def test_metric_renderer_uses_intervals_and_rejects_missing_evidence():
    render = module("render_readme_metrics")
    model = {"metrics": {"recall": {"value": 0.0, "ci95": [0.0, 0.0]}}, "exact_binomial_ci95": {"recall": [0.0, 0.5]}}
    assert render.estimate(model, "recall")["ci95"] == [0.0, 0.5]
    with pytest.raises(ValueError, match="nonfinite"):
        render.number(float("nan"))
    with pytest.raises(ValueError, match="marker"):
        render.replace_block("no markers", "METRICS", "content")
    original = "before<!-- METRICS:START -->old<!-- METRICS:END -->after"
    assert (
        render.replace_block(original, "METRICS", "new")
        == "before<!-- METRICS:START -->\nnew\n<!-- METRICS:END -->after"
    )


def test_retired_paths_and_unsupported_readme_claims_fail_hygiene(tmp_path):
    hygiene = module("check_repo_hygiene")
    (tmp_path / "README.md").write_text("# Research\n")
    assert not hygiene.inspect(tmp_path)
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    (tmp_path / "README.md").write_text("enterprise-grade [missing](absent.md)\n")
    assert len(hygiene.inspect(tmp_path)) == 3


def test_audit_traceability_requires_every_id_once_and_local_evidence(tmp_path):
    check = module("check_repo_hygiene").audit_gaps
    path = tmp_path / "docs/AUDIT.md"
    assert check(path)
    path.parent.mkdir()
    (tmp_path / "evidence.py").touch()
    original = "| A001 | first |\n| A002 | second |\n## Current Dispositions\n"
    row = "| A001, A002 | Partial | Deployment pending | [implementation](../evidence.py) |\n"
    path.write_text(original + row)
    assert not check(path)
    for invalid in (
        row + row,
        row.replace(", A002", ""),
        row.replace("A002", "A099"),
        row.replace("Partial", "Maybe"),
        row.replace("Deployment pending", ""),
        row.replace("[implementation](../evidence.py)", "unverified"),
        row.replace("evidence.py", "missing.py"),
        row.replace("../evidence.py", "../../outside.py"),
        row.rstrip("|\n"),
    ):
        path.write_text(original + invalid)
        assert check(path), invalid
