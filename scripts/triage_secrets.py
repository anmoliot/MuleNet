"""Classify reviewed historical defaults and cryptographically verified source digests."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL_DEFAULTS = {
    "b1bdec80c6abb0ccaf6a32cab1ba9dd86f5e3a57:.env.example:generic-api-key:15",
    "5fa54036f6a05a571f3c27e9fa1669bfac2d9fed:backend/src/main/java/com/mulenet/api/config/JwtUtil.java:generic-api-key:28",
    "5fa54036f6a05a571f3c27e9fa1669bfac2d9fed:backend/src/test/resources/application.properties:generic-api-key:21",
}
ROTATED_PROVIDER_CREDENTIAL = "cc68c1159c1e37a6d579634d8a76dba6cfad98b8:render.yaml:deployment-literal-secret:34"
ROTATION_ATTESTATION = "Operator attestation (2026-12-07): historical Render provider credential rotated."
PYTHON_PUBLIC_GPG_FINGERPRINT = "7169605F62C751356D054A26A821E680E5FA6305"


def public_fingerprint_finding(finding):
    if finding["RuleID"] != "generic-api-key" or finding["File"] != "reports/trivy-ml.json":
        return False
    try:
        content = blob(finding["Commit"], finding["File"])
        report = json.loads(content)
        line = content.decode().splitlines()[finding["StartLine"] - 1].strip().removesuffix(",")
        value = f"GPG_KEY={PYTHON_PUBLIC_GPG_FINGERPRINT}"
        config = report["Metadata"]["ImageConfig"]
        if line == json.dumps(value):
            return value in config["config"]["Env"]
        if line == f'"created_by": "ENV {value}"':
            return any(item.get("created_by") == f"ENV {value}" for item in config["history"])
    except (ValueError, KeyError, IndexError, TypeError, subprocess.CalledProcessError):
        return False
    return False


def blob(commit, path):
    if not re.fullmatch(r"[a-f0-9]{40}", commit) or path.startswith(("/", "-")) or ".." in Path(path).parts:
        raise ValueError("Invalid scanner object reference")
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT, stderr=subprocess.DEVNULL)


def checksum_finding(finding):
    if finding["RuleID"] != "generic-api-key" or not re.fullmatch(r"reports/[a-z][a-z0-9-]*\.json", finding["File"]):
        return False
    try:
        content = blob(finding["Commit"], finding["File"])
        report = json.loads(content)
        line = content.decode().splitlines()[finding["StartLine"] - 1].strip().removesuffix(",")
        pair = json.loads("{" + line + "}")
        if len(pair) != 1:
            return False
        source, digest = next(iter(pair.items()))
        sources = report.get("source_sha256", {})
        if not isinstance(sources, dict) or not re.fullmatch(r"[a-f0-9]{64}", digest) or sources.get(source) != digest:
            return False
        original = blob(finding["Commit"], source)
        lf = original.replace(b"\r\n", b"\n")
        return digest in {hashlib.sha256(value).hexdigest() for value in (original, lf, lf.replace(b"\n", b"\r\n"))}
    except (ValueError, KeyError, IndexError, TypeError, subprocess.CalledProcessError):
        return False


def classify_finding(finding, rotation_attested):
    if checksum_finding(finding):
        return "verified_source_checksum_false_positive"
    if public_fingerprint_finding(finding):
        return "official_python_public_gpg_fingerprint"
    if finding["Fingerprint"] in HISTORICAL_DEFAULTS:
        return "historical_default_retired_rotate_existing_installations"
    if (
        finding["Fingerprint"] == ROTATED_PROVIDER_CREDENTIAL
        and finding["Commit"] == "cc68c1159c1e37a6d579634d8a76dba6cfad98b8"
        and finding["RuleID"] == "deployment-literal-secret"
        and finding["File"] == "render.yaml"
        and finding["StartLine"] == 34
        and rotation_attested
    ):
        return "historical_provider_credential_rotated_operator_attested"
    return "untriaged_blocking"


def finding_metadata(finding, status):
    return {key: finding[key] for key in ("RuleID", "File", "StartLine", "Commit", "Fingerprint")} | {"status": status}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "reports/gitleaks-history.json")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/gitleaks-triage.json")
    args = parser.parse_args()
    input_bytes = args.input.read_bytes()
    findings = json.loads(input_bytes)
    rotation_attested = ROTATION_ATTESTATION in (ROOT / "docs/SECURITY_EXCEPTIONS.md").read_text(encoding="utf-8")
    results = []
    for finding in findings:
        status = classify_finding(finding, rotation_attested)
        results.append(finding_metadata(finding, status))
    untriaged = [row for row in results if row["status"] == "untriaged_blocking"]
    report = {
        "findings": results,
        "untriaged": len(untriaged),
        "untriaged_findings": untriaged,
        "input_sha256": hashlib.sha256(input_bytes).hexdigest(),
        "public_fingerprint_source": "https://github.com/docker-library/python/blob/master/3.13/slim-trixie/Dockerfile",
        "history_rewritten": False,
        "provider_credential_rotation": {
            "attested_by_operator": rotation_attested,
            "finding_fingerprint": ROTATED_PROVIDER_CREDENTIAL,
            "evidence_kind": "operator_attestation_not_independent_provider_verification",
        },
        "current_control": "Legacy signer removed; independent generated per-install signing keys required; old IDP users must be revoked by existing operators",
    }
    args.out.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "findings": len(results),
                "untriaged": report["untriaged"],
                "untriaged_findings": untriaged,
                "provider_rotation_attested": rotation_attested,
            },
            sort_keys=True,
        )
    )
    if report["untriaged"]:
        raise SystemExit("Untriaged secret findings block the security gate")


if __name__ == "__main__":
    main()
