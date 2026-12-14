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
            )
        }
    )
    experiments = {name: json.loads((reports / filename).read_bytes()) for name, filename in experiment_files.items()}
    (reports / "metrics.json").write_text(
        json.dumps(
            {
                "experiments": experiments,
                "production_approved": False,
                "scope": "Simulated datasets; full-network AMLworld temporal flow results; entity split non-estimable",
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
        (reports / f"{section}.json").write_text(json.dumps(results, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print("PASS: assembled measured report sections; production_approved=false; primary non-estimability retained")


if __name__ == "__main__":
    main()
