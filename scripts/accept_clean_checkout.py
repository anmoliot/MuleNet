"""Run the literal Make acceptance from an initially clean Git checkout."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ("setup", "data", "train", "eval", "bench", "test", "lint")


def command(dataset, run_id, epochs, allow_synthetic):
    if dataset not in {"sim", "amlworld", "paysim"} or epochs < 1:
        raise ValueError("Explicit dataset and positive epochs required")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", run_id):
        raise ValueError("Run id must be a plain identifier")
    if dataset == "sim" and not allow_synthetic:
        raise ValueError("Simulator acceptance requires explicit --allow-synthetic")
    if dataset != "sim" and allow_synthetic:
        raise ValueError("Synthetic opt-in is only for the simulator, never a benchmark fallback")
    return [
        "make",
        f"DATASET={dataset}",
        f"RUN_ID={run_id}",
        f"EPOCHS={epochs}",
        f"ALLOW_SYNTHETIC={int(allow_synthetic)}",
        *TARGETS,
    ]


def require_clean(root):
    status = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=root, text=True)
    if status.strip():
        raise ValueError("Acceptance requires a clean initial checkout; preserve changes and use a fresh clone")


def source_hashes(root):
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0")
    return {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in names
        if name and not name.startswith("reports/")
    }


def image_id(image):
    return subprocess.check_output(
        ["docker", "image", "ls", "--no-trunc", "--quiet", image], cwd=ROOT, text=True
    ).strip()


def provisioning(run_id, environment):
    overrides = [name for name in ("MULENET_TEST_MODEL_DIR", "MULENET_ML_TEST_IMAGE") if environment.get(name)]
    if overrides:
        raise ValueError(f"Clean acceptance refuses inherited provisioning overrides: {', '.join(overrides)}")
    image = f"mulenet/ml:test-{run_id}"
    if image_id(image):
        raise FileExistsError("Run-specific application image already exists; select a fresh run id")
    model = ROOT / "artifacts" / f"{run_id}-sim-temporal"
    if model.exists():
        raise FileExistsError("Run-specific model already exists; select a fresh run id")
    return {"image": image, "model": model.relative_to(ROOT).as_posix(), "application_image_preexisting": False}


def verify_provisioning(run_id, expected):
    path = ROOT / "reports/runs" / run_id / "ml-image.json"
    smoke = json.loads(path.read_bytes())
    current_image = image_id(expected["image"])
    model = ROOT / expected["model"]
    manifest = model / "manifest.json"
    if not (
        smoke.get("pass") is True
        and smoke.get("image") == expected["image"]
        and smoke.get("image_id") == current_image
        and smoke.get("source_unchanged_during_run") is True
        and manifest.is_file()
    ):
        raise ValueError("Make did not provision and verify its declared image and model")
    return dict(
        expected,
        image_id=current_image,
        image_smoke_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        model_manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
        verified=True,
    )


def run(dataset, run_id, epochs, allow_synthetic):
    invocation = command(dataset, run_id, epochs, allow_synthetic)
    require_clean(ROOT)
    missing = [name for name in ("git", "make", "uv", "npm", "docker", "mvn") if not shutil.which(name)]
    if missing:
        raise ValueError(f"Required acceptance tools missing: {', '.join(missing)}")
    expected = provisioning(run_id, os.environ)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    before = source_hashes(ROOT)
    tools = ROOT / ".tools"
    tools.mkdir(exist_ok=True)
    log = tools / "clean-checkout.log"
    with log.open("w", encoding="utf-8") as stream:
        execution = subprocess.run(invocation, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=False)
    after = source_hashes(ROOT)
    unchanged = before == after
    provisioned = dict(expected, verified=False)
    provisioning_error = None
    if execution.returncode == 0:
        try:
            provisioned = verify_provisioning(run_id, expected)
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            provisioning_error = str(exc)
    report = {
        "scope": "Clean-start local Make acceptance, not primary benchmark effectiveness or production approval",
        "git_sha": commit,
        "initial_git_clean": True,
        "dataset": dataset,
        "data_provenance": "synthetic",
        "explicit_allow_synthetic": allow_synthetic,
        "command": invocation,
        "exit_code": execution.returncode,
        "source_unchanged": unchanged,
        "source_sha256": before,
        "passed": execution.returncode == 0 and unchanged and provisioned["verified"],
        "log": log.relative_to(ROOT).as_posix(),
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "provisioning": provisioned,
        "provisioning_error": provisioning_error,
        "test_model_directory": expected["model"],
        "limitations": [
            "Generated reports intentionally dirty the output tree after a clean start",
            "Simulator success cannot stand in for AMLworld train/eval",
            "No source, model or metric is substituted when a Make target fails",
        ],
        "production_approved": False,
    }
    target = ROOT / "reports/clean-checkout.json"
    target.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "source_sha256"}, sort_keys=True))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["sim", "amlworld", "paysim"], required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--allow-synthetic", action="store_true")
    args = parser.parse_args()
    try:
        result = run(args.dataset, args.run_id, args.epochs, args.allow_synthetic)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Clean-checkout acceptance refused: {exc}\n")
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
