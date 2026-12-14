"""Require completed security evidence; unknown or vulnerable results fail closed."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_IMAGE_SCANNER = "aquasec/trivy:0.76.2@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb"


def assess(directory):
    checks = {}
    digests = {}

    def read(name):
        path = directory / name
        content = path.read_bytes()
        digests[name] = hashlib.sha256(content).hexdigest()
        return json.loads(content)

    def tests_passed(report):
        current = report.get("source_sha256", {})
        return (
            bool(current)
            and report["exit_code"] == 0
            and report["source_unchanged_during_run"]
            and report["passed"] > 0
            and report["failed"] == report["skipped"] == 0
            and all(
                hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest for name, digest in current.items()
            )
        )

    def frontend_image_passed(report):
        smoke = read("frontend-image.json")
        return (
            smoke.get("pass") is True
            and image_matches(report, "frontend", smoke["image_id"])
            and bool(report["Results"])
            and not any(result.get("Vulnerabilities") for result in report["Results"])
        )

    def image_matches(report, service, image_id=None):
        expected = f"mulenet/{service}:local"
        if report["ArtifactName"] == expected and not (directory / f"image-scan-{service}.json").exists():
            return image_id is None or report["Metadata"]["ImageID"] == image_id
        receipt = read(f"image-scan-{service}.json")
        sbom = read(f"sbom-{service}-image.json")
        return (
            report["ArtifactName"] == "/input/image.tar"
            and report["ArtifactType"] == "container_image"
            and receipt.get("passed") is True
            and receipt.get("image") == expected
            and (image_id is None or receipt.get("image_id") == image_id)
            and receipt.get("config_id") == report["Metadata"]["ImageID"]
            and receipt.get("mode") == "read_only_archive"
            and receipt.get("scanner") == EXPECTED_IMAGE_SCANNER
            and receipt.get("docker_socket_mounted") is False
            and receipt.get("scanner_uid", 0) > 0
            and receipt.get("image_unchanged_during_scan") is True
            and receipt.get("scanner_exit_codes") == [0, 0]
            and receipt.get("scan_sha256") == digests[f"trivy-{service}.json"]
            and receipt.get("sbom_sha256") == digests[f"sbom-{service}-image.json"]
            and sbom.get("bomFormat") == "CycloneDX"
            and bool(sbom.get("components"))
            and receipt.get("source_sha256")
            == {
                "scripts/scan_image_archive.py": hashlib.sha256(
                    (ROOT / "scripts/scan_image_archive.py").read_bytes()
                ).hexdigest()
            }
        )

    def platform_passed(report):
        required = {
            "PlatformIntegrationTest",
            "ClientContractTest",
            "PrivacyCodecTest",
            "ReviewPolicyTest",
            "SecurityBoundaryTest",
            "StageTelemetryTest",
        }
        executed = {case["class"].rsplit(".", 1)[-1] for case in report.get("cases", [])}
        return tests_passed(report) and required <= executed

    def ml_image_passed(report):
        if not report["Results"] or any(result.get("Vulnerabilities") for result in report["Results"]):
            return False
        smoke = read("ml-image.json")
        current = smoke.get("source_sha256", {})
        required = {
            "ml_service/serving.py",
            "ml_service/Dockerfile",
            "ml_service/runtime-packages.lock",
            "uv.lock",
            "pyproject.toml",
        }
        return (
            smoke.get("pass") is True
            and smoke.get("source_unchanged_during_run") is True
            and required <= current.keys()
            and smoke.get("copied_source_sha256") == current
            and smoke.get("lock_sha256") == current.get("ml_service/runtime-packages.lock")
            and smoke.get("uid") == smoke.get("gid") == 10001
            and smoke.get("network") == "none"
            and smoke.get("capabilities_dropped") == "ALL"
            and smoke.get("no_new_privileges") is True
            and smoke.get("read_only_verified") is True
            and smoke.get("tools_absent") is True
            and smoke.get("imports_verified") is True
            and smoke.get("image") == "mulenet/ml:local"
            and image_matches(report, "ml", smoke["image_id"])
            and all(
                hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest for name, digest in current.items()
            )
        )

    def gitleaks_passed(report):
        read("gitleaks-history.json")
        return (
            report["untriaged"] == 0
            and report["untriaged"] == len(report["untriaged_findings"])
            and report["provider_credential_rotation"]["attested_by_operator"] is True
            and report["input_sha256"] == digests["gitleaks-history.json"]
        )

    validators = {
        "python-security.json": lambda r: not r["vulnerabilities"] and not r["uncovered_packages"],
        "npm-audit.json": lambda r: not r.get("error") and r["metadata"]["vulnerabilities"]["total"] == 0,
        "gitleaks-triage.json": gitleaks_passed,
        "unsafe-paths.json": lambda r: r["files_checked"] > 0 and not r["findings"],
        "security-python-tests.json": tests_passed,
        "platform-tests.json": platform_passed,
        "dependency-check-report.json": lambda r: (
            bool(r["dependencies"]) and not any(d.get("vulnerabilities") for d in r["dependencies"])
        ),
        "trivy-ml.json": ml_image_passed,
        "trivy-backend.json": lambda r: (
            bool(r["Results"])
            and not any(d.get("Vulnerabilities") for d in r["Results"])
            and image_matches(r, "backend")
        ),
        "trivy-frontend.json": frontend_image_passed,
    }
    for name, validator in validators.items():
        try:
            checks[name] = "passed" if validator(read(name)) else "failed"
        except (OSError, KeyError, TypeError, ValueError):
            checks[name] = "missing_or_invalid"
    return {
        "checks": checks,
        "input_sha256": digests,
        "passed": all(value == "passed" for value in checks.values()),
        "scope": "Local receipt aggregation; not proof of hosted CI or production approval",
        "production_approved": False,
    }


def main():
    report = assess(ROOT / "reports")
    (ROOT / "reports/security-gate.json").write_text(
        json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, sort_keys=True))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
