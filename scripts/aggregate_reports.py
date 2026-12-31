"""Assemble evaluation artifacts without inventing absent measurements."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    reports = ROOT / "reports"
    experiment_files = {name: f"metrics-{name}.json" for name in ("sim-temporal", "sim-entity", "paysim-temporal")}
    experiment_files.update(
        {
            name: filename
            for variant in ("HI-Small", "LI-Small")
            for name, filename in (
                (f"amlworld-{variant}-small-component-diagnostic", f"metrics-amlworld-{variant}.json"),
                (f"amlworld-{variant}-temporal", f"metrics-amlworld-{variant}-temporal.json"),
                (f"amlworld-{variant}-entity", f"metrics-amlworld-{variant}-entity.json"),
                (f"amlworld-{variant}-gnn-temporal", f"metrics-amlworld-{variant}-gnn-temporal.json"),
            )
        }
    )
    experiments = {name: json.loads((reports / filename).read_bytes()) for name, filename in experiment_files.items()}
    (reports / "metrics.json").write_text(
        json.dumps(
            {
                "experiments": experiments,
                "production_approved": False,
                "scope": "Simulated datasets; full-network AMLworld temporal flow and GNN evaluations; entity split non-estimable",
            },
            sort_keys=True,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for section in ("ablation", "typology", "adversarial", "calibration"):
        results = {
            name: json.loads((reports / f"{section}-{name}.json").read_bytes())
            for name in ("sim-temporal", "sim-entity")
        }
        if section == "ablation":
            amlworld_names = [f"ablation-amlworld-{variant}-temporal.json" for variant in ("HI-Small", "LI-Small")]
            present = [(reports / name).exists() for name in amlworld_names]
            if any(present) and not all(present):
                raise ValueError("AMLworld GNN ablation requires both full-network variant reports or neither")
            for variant, name in zip(("HI-Small", "LI-Small"), amlworld_names, strict=True):
                if (reports / name).exists():
                    results[f"amlworld-{variant}-temporal"] = json.loads((reports / name).read_bytes())
        (reports / f"{section}.json").write_text(json.dumps(results, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print("PASS: assembled measured report sections; production_approved=false; primary non-estimability retained")


if __name__ == "__main__":
    main()
