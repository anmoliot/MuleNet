"""Create a reviewable platform reference from two bit-identical fresh executions."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from eval_smoke import ROOT, golden_path, validate_golden

sys.path.insert(0, str(ROOT / "ml_service"))
from mulenet_core.io import canonical_json


def record(paths, root=ROOT):
    reports = [json.loads(path.read_bytes()) for path in paths]
    reference = {
        "environment": reports[0]["environment"],
        "recipe_sources": reports[0]["recipe_sources"],
        "measurement": reports[0]["measurement"],
        "evidence": [
            {
                "path": path.resolve().relative_to(root.resolve()).as_posix(),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "execution_id": report["execution_id"],
            }
            for path, report in zip(paths, reports, strict=True)
        ],
        "scope": "Reviewed CPU platform regression reference, not a real-data benchmark or cross-platform equivalence",
    }
    validate_golden(reference, reference["environment"], reference["recipe_sources"], root)
    return reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs=2, type=Path)
    parser.add_argument("--replace-reviewed-reference", action="store_true")
    args = parser.parse_args()
    reference = record(args.reports)
    destination = golden_path(reference["environment"])
    if destination.exists() and not args.replace_reviewed_reference:
        parser.error("Reference exists; explicit --replace-reviewed-reference required after source/measurement review")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(canonical_json(reference))
    print(json.dumps({"recorded": destination.relative_to(ROOT).as_posix(), "acceptance_passed": False}))


if __name__ == "__main__":
    main()
