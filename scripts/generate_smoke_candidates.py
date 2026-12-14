"""Generate and validate two independent synthetic smoke-reference candidates."""

import base64
import json
import subprocess
import sys
import uuid

from eval_smoke import ROOT, environment, recipe_sources
from mulenet_core.io import canonical_json
from record_smoke_golden import record


def generate(root=ROOT):
    env = environment()
    recipe = recipe_sources(root)
    run_id = f"{env['platform']}-{uuid.uuid4().hex}"
    reports_dir = root / "reports/runs"
    reports_dir.mkdir(parents=True, exist_ok=True)
    reports = [reports_dir / f"eval-smoke-{run_id}-{index}.json" for index in (1, 2)]

    for report in reports:
        subprocess.run(
            [
                sys.executable,
                str(root / "scripts/eval_smoke.py"),
                "--allow-synthetic",
                "--record-only",
                "--out",
                str(report),
            ],
            cwd=root,
            check=True,
        )

    if recipe != recipe_sources(root):
        raise RuntimeError("Recipe source changed while generating smoke-reference candidates")

    candidate = record(reports, root)
    candidate_path = reports_dir / f"eval-smoke-candidate-{run_id}.json"
    candidate_path.write_bytes(canonical_json(candidate))
    return candidate_path, reports, candidate


def main():
    candidate_path, reports, candidate = generate()
    print(
        json.dumps(
            {
                "candidate": candidate_path.relative_to(ROOT).as_posix(),
                "independent_runs": len(candidate["evidence"]),
                "reports": [path.relative_to(ROOT).as_posix() for path in reports],
                "platform": candidate["environment"]["platform"],
                "validated": True,
                "acceptance_credit": False,
            },
            sort_keys=True,
        )
    )
    for path in reports:
        payload = base64.b64encode(path.read_bytes()).decode("ascii")
        print(f"SMOKE_REFERENCE_FILE {path.relative_to(ROOT).as_posix()} {payload}", flush=True)


if __name__ == "__main__":
    main()
