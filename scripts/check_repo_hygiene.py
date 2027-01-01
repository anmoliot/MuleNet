"""Fail when retired launchers, duplicate config or stale documentation reappear."""

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETIRED = (
    "render.yaml",
    "run_all.bat",
    "pytest.ini",
    ".flake8",
    "MuleNet_Kaggle_Trainer.ipynb",
    "DECISIONS.md",
    "DEMO_RUNBOOK.md",
    "FIXLOG.md",
    "METRICS_REPORT.md",
    "MODEL_CARD.md",
    "PITCH_SCRIPT.md",
)


def audit_gaps(path):
    """Check traceability only. An evidence link is not proof of remediation."""
    if not path.is_file():
        return ["Missing audit"]
    document = path.read_text(encoding="utf-8")
    baseline, heading, rest = document.partition("## Current Dispositions\n")
    original = re.findall(r"^\| (A\d{3}) \|", baseline, re.MULTILINE)
    if not heading or not original or len(set(original)) != len(original):
        return ["Missing disposition section or invalid baseline IDs"]
    counts = Counter()
    errors = []
    root = path.resolve().parents[1]
    for row in rest.partition("\n## ")[0].splitlines():
        if not row.startswith("| A"):
            continue
        cells = [cell.strip() for cell in row.split("|")[1:-1]]
        if len(cells) != 4:
            errors.append("Malformed disposition row")
            continue
        ids, status, rationale, evidence = cells
        counts.update(item.strip() for item in ids.split(","))
        if status not in {"Fixed", "Retired", "Partial", "Open"} or not rationale:
            errors.append(f"Invalid disposition: {ids}")
        links = re.findall(r"\[[^\]]+\]\(([^)#]+)\)", evidence)
        if not links:
            errors.append(f"Missing local evidence: {ids}")
        for link in links:
            target = (path.parent / link).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                errors.append(f"Invalid evidence for {ids}: {link}")
    for item in sorted(set(original) | set(counts)):
        if item not in original or counts[item] != 1:
            errors.append(f"Unknown, missing or duplicate disposition: {item}")
    return errors


def inspect(root):
    findings = [
        {"file": name, "reason": "retired duplicate, claim or execution path"}
        for name in RETIRED
        if (root / name).exists()
    ]
    readme = (root / "README.md").read_text(encoding="utf-8")
    for phrase in ("enterprise-grade", "direct integration", "0.0021", "49.8%", "FREEZE_IMMEDIATE"):
        if phrase.casefold() in readme.casefold():
            findings.append({"file": "README.md", "reason": f"Unsupported legacy claim: {phrase}"})
    for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", readme):
        if "://" not in target and not (root / target).is_file():
            findings.append({"file": "README.md", "reason": f"Missing local link: {target}"})
    return findings


def main():
    findings = inspect(ROOT)
    findings.extend({"file": "docs/AUDIT.md", "reason": issue} for issue in audit_gaps(ROOT / "docs/AUDIT.md"))
    report = {
        "findings": findings,
        "passed": not findings,
        "scope": "Retired paths, README links/claims and baseline audit traceability; not remediation verification",
    }
    (ROOT / "reports/repository-hygiene.json").write_text(
        json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, sort_keys=True))
    raise SystemExit(1 if findings else 0)


if __name__ == "__main__":
    main()
