"""Run actual Java acceptance checks and derive outcomes from Surefire XML."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIAGNOSTIC = re.compile(
    r"^\[ERROR\]|BUILD FAILURE|Caused by:|Could not resolve|Failed to execute|No tests to run|"
    r"No compiler is provided|JAVA_HOME.*not defined|mvn: .*not found|Network access is denied|"
    r"Network is unreachable|Temporary failure in name resolution",
    re.IGNORECASE,
)


def build_maven_command(tests, *, is_windows=None, which=shutil.which):
    command = ["mvn", "-B", "-ntp", f"-Dtest={tests}", "clean", "verify"]
    if is_windows is None:
        is_windows = os.name == "nt"
    if not is_windows:
        return command
    executable = which("mvn.cmd") or which("mvn")
    if not executable:
        raise FileNotFoundError("Maven is required; no mvn.cmd or mvn executable was found")

    def quote(value):
        return "'" + value.replace("'", "''") + "'"

    script = "& " + " ".join(quote(value) for value in [executable, *command[1:]]) + "; exit $LASTEXITCODE"
    return ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script]


def failure_diagnostics(output):
    selected = []
    for line in output.splitlines():
        if not DIAGNOSTIC.search(line.strip()):
            continue
        safe = re.sub(r"(?i)((?:password|token|secret|api[_-]?key)\s*[=:]\s*)\S+", r"\1[REDACTED]", line)
        safe = re.sub(r"(?i)(https?://)[^/@\s]+:[^/@\s]+@", r"\1[REDACTED]@", safe)
        selected.append(safe[-1000:])
    return selected[-30:]


def wsl_environment(environment):
    names = (
        "MULENET_TEST_MODEL_DIR",
        "MULENET_ML_TEST_IMAGE",
        "MULENET_BENCH_MODEL",
        "MULENET_BENCH_ARRIVALS",
        "MULENET_BROWSER_NODE",
        "MULENET_BROWSER_FRONTEND_DIR",
        "PLAYWRIGHT_BROWSERS_PATH",
    )
    return [f"{name}={environment[name]}" for name in names if environment.get(name)]


def related_receipts(report, output):
    for test_class, filename in (
        ("PlatformBrowserTest", "frontend-java-tests.json"),
        ("OidcBrowserTest", "oidc-java-tests.json"),
    ):
        names = {test_class, "ReviewPolicyTest"}
        cases = [case for case in report["cases"] if case["class"].rsplit(".", 1)[-1] in names]
        if not any(case["class"].rsplit(".", 1)[-1] == test_class for case in cases):
            continue
        subset = dict(
            report,
            cases=cases,
            derived_from=output.name,
            derived_from_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
            scope=f"{test_class} and policy cases from the actual parent execution; not another test run",
        )
        for status in ("passed", "failed", "skipped"):
            subset[status] = sum(case["status"] == status for case in cases)
        target = ROOT / "reports" / filename
        if target.resolve() != output.resolve():
            target.write_text(json.dumps(subset, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wsl", action="store_true")
    parser.add_argument(
        "--tests",
        default="PlatformIntegrationTest,EventOrderingIntegrationTest,LedgerObservationMigrationTest,PrivacyCodecTest,ClientContractTest,SecurityBoundaryTest,ReviewPolicyTest,StageTelemetryTest",
    )
    parser.add_argument("--out", type=Path, default=ROOT / "reports/platform-tests.json")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_,$*.-]+", args.tests):
        parser.error("--tests may contain only Java test names separated by commas")
    paths = sorted(
        [p for p in (ROOT / "backend/src").rglob("*") if p.is_file()]
        + [ROOT / "backend/pom.xml", ROOT / "backend/.mvn/maven.config", ROOT / "contracts/ml-openapi.json"]
        + ([ROOT / "bench/gnn_service.py"] if os.environ.get("MULENET_BENCH_MODEL") == "gnn" else [])
        + [
            ROOT / name
            for name in ("KeycloakRealm.json", "docker-compose.yml", "docker-compose.oidc.yml", ".env.example")
        ]
    )
    hashes = {
        str(path.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths
    }
    report_directory = ROOT / "backend/target/surefire-reports"
    prior = {
        p.name: (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
        for p in report_directory.glob("TEST-*.xml")
    }
    command = build_maven_command(args.tests, is_windows=False if args.wsl else None)
    if args.wsl:
        drive = ROOT.drive[0].lower()
        location = f"/mnt/{drive}" + ROOT.as_posix()[2:] + "/backend"
        command = [
            "wsl",
            "--user",
            "root",
            "--cd",
            location,
            "--exec",
            "env",
            "JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64",
            *wsl_environment(os.environ),
            *command,
        ]
    result = subprocess.run(
        command,
        cwd=ROOT / "backend",
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    log = ROOT / ".tools/platform-test.log"
    log.parent.mkdir(exist_ok=True)
    log.write_text(result.stdout, encoding="utf-8")
    cases = []
    requested = set(args.tests.split(","))
    for xml in sorted(report_directory.glob("TEST-*.xml")):
        if prior.get(xml.name) == (xml.stat().st_mtime_ns, hashlib.sha256(xml.read_bytes()).hexdigest()):
            continue
        tree = ET.parse(xml)
        if tree.getroot().attrib.get("name", "").rsplit(".", 1)[-1] not in requested:
            continue
        for case in tree.findall(".//testcase"):
            status = (
                "failed"
                if case.find("failure") is not None or case.find("error") is not None
                else "skipped"
                if case.find("skipped") is not None
                else "passed"
            )
            cases.append({"class": case.attrib["classname"], "name": case.attrib["name"], "status": status})
    unchanged = all(
        hashlib.sha256(path.read_bytes()).hexdigest() == hashes[str(path.relative_to(ROOT)).replace("\\", "/")]
        for path in paths
    )
    report = {
        "command": command,
        "exit_code": result.returncode,
        "cases": cases,
        "test_phase_executed": bool(cases),
        "source_sha256": hashes,
        "source_unchanged_during_run": unchanged,
        **{status: sum(case["status"] == status for case in cases) for status in ("passed", "failed", "skipped")},
    }
    if result.returncode or not cases:
        report["failure_diagnostics"] = failure_diagnostics(result.stdout)
    coverage_path = ROOT / "backend/target/site/jacoco/jacoco.xml"
    policy_coverage = None
    if coverage_path.exists() and result.returncode == 0:
        for measured in ET.parse(coverage_path).findall(".//class"):
            if measured.attrib["name"] == "com/mulenet/api/platform/ReviewPolicy":
                policy_coverage = {
                    counter.attrib["type"]: {name: int(counter.attrib[name]) for name in ("covered", "missed")}
                    for counter in measured.findall("counter")
                }
    report["policy_coverage"] = policy_coverage
    if not policy_coverage or any(
        policy_coverage[name]["covered"] / max(1, sum(policy_coverage[name].values())) < 0.8
        for name in ("LINE", "BRANCH")
    ):
        report["exit_code"] = 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")
    related_receipts(report, args.out)
    print("\n".join(line for line in result.stdout.splitlines() if "BUILD " in line or "Tests run:" in line)[-2000:])
    print(
        json.dumps({k: v for k, v in report.items() if k not in {"cases", "source_sha256", "command"}}, sort_keys=True)
    )
    raise SystemExit(
        result.returncode
        if result.returncode
        else 1
        if report["exit_code"]
        else 1
        if not cases or not unchanged or report["failed"] or report["skipped"]
        else 0
    )


if __name__ == "__main__":
    main()
