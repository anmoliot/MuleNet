"""Train/evaluate fresh seeded candidates and compare generated numerical evidence."""

import argparse
import hashlib
import json
import math
import platform
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TOLERANCE = (1e-6, 1e-5)
sys.path.insert(0, str(ROOT / "ml_service"))

from eval.run_eval import evaluate
from mulenet_core.environment import package_version
from mulenet_core.io import canonical_json, write_dataset
from mulenet_core.schema import FeatureConfig, feature_schema_hash
from simulation.generator import SimulationConfig, generate
from training.experiment import train_experiment


def differences(
    expected,
    actual,
    path="root",
    *,
    atol=DEFAULT_TOLERANCE[0],
    rtol=DEFAULT_TOLERANCE[1],
):
    if isinstance(expected, dict) and isinstance(actual, dict):
        if expected.keys() != actual.keys():
            return [f"{path}: object keys differ"]
        return [
            failure
            for key in expected
            for failure in differences(expected[key], actual[key], f"{path}.{key}", atol=atol, rtol=rtol)
        ]
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return [f"{path}: list lengths differ"]
        return [
            failure
            for i, (left, right) in enumerate(zip(expected, actual, strict=True))
            for failure in differences(left, right, f"{path}[{i}]", atol=atol, rtol=rtol)
        ]
    if type(expected) is not type(actual):
        return [f"{path}: value types differ"]
    if isinstance(expected, float):
        return (
            []
            if math.isfinite(expected)
            and math.isfinite(actual)
            and math.isclose(expected, actual, abs_tol=atol, rel_tol=rtol)
            else [f"{path}: {actual} != {expected}"]
        )
    return [] if expected == actual else [f"{path}: values differ"]


def environment():
    machine = platform.machine().lower()
    return {
        "python": platform.python_version(),
        "platform": platform.system().lower(),
        "architecture": {"amd64": "x86_64", "aarch64": "arm64"}.get(machine, machine),
        "packages": {
            name: package_version(name)
            for name in ("torch", "torch-geometric", "numpy", "scipy", "scikit-learn", "xgboost", "networkx")
        },
    }


def recipe_sources(root=ROOT):
    paths = [root / name for name in ("pyproject.toml", "uv.lock", ".python-version", "scripts/eval_smoke.py")]
    paths += [
        path
        for directory in ("mulenet_core", "training", "simulation", "eval")
        for path in (root / "ml_service" / directory).rglob("*.py")
    ]
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for path in sorted(paths)
    }


def golden_path(env, root=ROOT):
    if env["platform"] not in {"linux", "windows"} or env["architecture"] != "x86_64":
        raise ValueError("No reviewed golden for this platform/architecture; no cross-platform fallback")
    return root / "reports/golden" / f"eval-smoke-{env['platform']}-{env['architecture']}.json"


def validate_golden(golden, env, recipe, root=ROOT):
    if golden["environment"] != env:
        raise ValueError("Golden environment differs; review pinned runtime before regenerating")
    if golden["recipe_sources"] != recipe:
        raise ValueError("Golden recipe differs; review source changes before regenerating")
    evidence = golden["evidence"]
    if len(evidence) != 2 or len({item["execution_id"] for item in evidence}) != 2:
        raise ValueError("Golden requires two distinct measured executions")
    for item in evidence:
        path = (root / item["path"]).resolve()
        if not path.is_relative_to((root / "reports/runs").resolve()):
            raise ValueError("Golden evidence must be retained under reports/runs")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("Golden evidence digest mismatch")
        report = json.loads(raw)
        if (
            report["execution_id"] != item["execution_id"]
            or report["comparison_status"] != "recorded_not_compared"
            or report["passed"] is not False
            or report["environment"] != env
            or report["recipe_sources"] != recipe
            or not report["source_unchanged_during_run"]
            or canonical_json(report["measurement"]) != canonical_json(golden["measurement"])
        ):
            raise ValueError("Golden must exactly match both unchanged-source recorded executions")
    if differences(golden["measurement"], golden["measurement"]):
        raise ValueError("Golden contains nonfinite measurements")


def run(directory, *, allow_synthetic):
    if not allow_synthetic:
        raise ValueError("Smoke simulation requires explicit --allow-synthetic")
    config = SimulationConfig(components=6, accounts_per_component=10, days=18, noise_events_per_day=2)
    ledger = []
    dataset = generate(config, ledger)
    data_path = directory / "smoke.json"
    digest = write_dataset(dataset, data_path)
    data_path.with_suffix(".cashouts.json").write_bytes(canonical_json({"data_hash": digest, "events": ledger}))
    result = {
        "data_provenance": "synthetic",
        "data_hash": digest,
        "feature_schema_hash": feature_schema_hash(),
        "splits": {},
    }
    for split in ("temporal", "entity"):
        candidate = directory / split
        train_experiment(dataset, "sim", split, candidate, FeatureConfig(), epochs=2)
        report = evaluate("sim", data_path, split, candidate, directory / f"metrics-{split}.json", True)
        result["splits"][split] = {
            "operating_model": report["metadata"]["operating_model"],
            "models": report["models"],
            "typology": report["typology"],
            "adversarial": report["adversarial"],
            "time_to_detect": report["time_to_detect"],
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-synthetic", action="store_true")
    parser.add_argument(
        "--record-only", action="store_true", help="Collect a non-passing reference candidate; never used by CI"
    )
    parser.add_argument("--out", type=Path, default=ROOT / "reports/eval-smoke.json")
    args = parser.parse_args()
    env = environment()
    recipe = recipe_sources()
    golden = golden_path(env)
    if not args.allow_synthetic:
        parser.error("Pass --allow-synthetic for this explicitly simulated check")
    reference = None
    if not args.record_only:
        if not golden.is_file():
            parser.error("Platform golden missing; record two independent runs and review with record_smoke_golden.py")
        reference = json.loads(golden.read_bytes())
        validate_golden(reference, env, recipe)
    with tempfile.TemporaryDirectory(prefix="mulenet-eval-") as temporary:
        measurement = run(Path(temporary), allow_synthetic=True)
    failures = [] if args.record_only else differences(reference["measurement"], measurement)
    unchanged = recipe == recipe_sources()
    if not unchanged:
        failures.append("Source changed during execution")
    passed = not args.record_only and not failures
    legacy = ROOT / "reports/golden/eval-smoke.json"
    report = {
        "execution_id": str(uuid.uuid4()),
        "measurement": measurement,
        "passed": passed,
        "differences": failures,
        "comparison_status": "recorded_not_compared" if args.record_only else "compared",
        "golden_updated": False,
        "golden_sha256": None if args.record_only else hashlib.sha256(golden.read_bytes()).hexdigest(),
        "recipe_sources": recipe,
        "source_unchanged_during_run": unchanged,
        "legacy_reference": {
            "sha256": hashlib.sha256(legacy.read_bytes()).hexdigest(),
            "differences": differences(json.loads(legacy.read_bytes()), measurement),
            "acceptance_credit": False,
        },
        "tolerance": {
            "default": {"absolute": DEFAULT_TOLERANCE[0], "relative": DEFAULT_TOLERANCE[1]},
            "metric_overrides": {},
            "rationale": "All metrics use the strict default within a reviewed platform and pinned runtime; no cross-platform equivalence claim.",
        },
        "scope": "Fresh CPU training and held-out evaluation; no production-effectiveness claim",
        "environment": env,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(canonical_json(report))
    print(
        json.dumps(
            {"passed": passed, "comparison_status": report["comparison_status"], "differences": failures[:10]},
            sort_keys=True,
        )
    )
    raise SystemExit(0 if not failures else 1)


if __name__ == "__main__":
    main()
