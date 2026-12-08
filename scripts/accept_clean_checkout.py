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


def run(dataset, run_id, epochs, allow_synthetic):
    invocation = command(dataset, run_id, epochs, allow_synthetic)
    require_clean(ROOT)
    missing = [name for name in ("git", "make", "uv", "npm", "docker", "mvn") if not shutil.which(name)]
    if missing:
        raise ValueError(f"Required acceptance tools missing: {', '.join(missing)}")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    before = source_hashes(ROOT)
    tools = ROOT / ".tools"
    tools.mkdir(exist_ok=True)
    log = tools / "clean-checkout.log"
    with log.open("w", encoding="utf-8") as stream:
        execution = subprocess.run(invocation, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=False)
    after = source_hashes(ROOT)
    unchanged = before == after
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
        "passed": execution.returncode == 0 and unchanged,
        "log": log.relative_to(ROOT).as_posix(),
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "test_model_directory": os.environ.get("MULENET_TEST_MODEL_DIR"),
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
