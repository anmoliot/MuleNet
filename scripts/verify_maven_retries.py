"""Exercise the shared Resolver 1.9/2.x retry configuration against a local HTTP repository."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "backend/.mvn/maven.config"
PREFIX = "-Daether.connector.http.retryHandler."
PREFIXES = (PREFIX, "-Daether.transport.http.retryHandler.")
PARENT = b"""<project xmlns="http://maven.apache.org/POM/4.0.0">
<modelVersion>4.0.0</modelVersion><groupId>org.mulenet.retry.fixture</groupId>
<artifactId>parent</artifactId><version>1</version><packaging>pom</packaging></project>"""
CHILD = """<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion>
<parent><groupId>org.mulenet.retry.fixture</groupId><artifactId>parent</artifactId>
<version>1</version><relativePath/></parent><artifactId>child</artifactId><packaging>pom</packaging></project>"""


def configuration(raw):
    lines = raw.decode("utf-8").splitlines()
    if len(lines) != 6 or any(not line.startswith(PREFIXES) for line in lines):
        raise ValueError("Expected only explicit Resolver 1.9/2.x retry properties")
    generations = {}
    for prefix in PREFIXES:
        values = dict(line.removeprefix(prefix).split("=", 1) for line in lines if line.startswith(prefix))
        if values != {"count": "8", "interval": "10000", "intervalMax": "120000"}:
            raise ValueError("Unexpected retry bounds; review the fixture and build configuration together")
        generations[prefix] = values
    return generations


def maven_command(executable, arguments):
    if os.name != "nt":
        return [executable, *arguments]
    quoted = ["'" + value.replace("'", "''") + "'" for value in (executable, *arguments)]
    return [
        "powershell.exe",
        "-NoLogo",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        "& " + " ".join(quoted) + "; exit $LASTEXITCODE",
    ]


def exercise(executable, raw, name, status, failures, expected_attempts, expected_success):
    attempts = []

    class Repository(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.endswith("/parent-1.pom"):
                attempts.append(status if len(attempts) < failures else 200)
                code = attempts[-1]
                payload = PARENT if code == 200 else b"injected repository response"
            elif self.path.endswith(".sha1"):
                code, payload = 200, hashlib.sha1(PARENT, usedforsecurity=False).hexdigest().encode()
            else:
                code, payload = 404, b"fixture artifact not found"
            self.send_response(code)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Repository) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with tempfile.TemporaryDirectory(prefix="mulenet-maven-retry-") as directory:
                folder = Path(directory)
                (folder / ".mvn").mkdir()
                (folder / ".mvn/maven.config").write_bytes(raw)
                (folder / "pom.xml").write_text(CHILD, encoding="utf-8")
                settings = folder / "settings.xml"
                settings.write_text(
                    "<settings><mirrors><mirror><id>injected-local-repository</id>"
                    f"<url>http://127.0.0.1:{server.server_port}/</url><mirrorOf>*</mirrorOf>"
                    "</mirror></mirrors></settings>",
                    encoding="utf-8",
                )
                arguments = [
                    "-B",
                    "-ntp",
                    "-s",
                    str(settings),
                    f"-Dmaven.repo.local={folder / 'repository'}",
                    *(f"{prefix}interval=1" for prefix in PREFIXES),
                    *(f"{prefix}intervalMax=10" for prefix in PREFIXES),
                    "validate",
                ]
                environment = dict(os.environ)
                for key in ("MAVEN_ARGS", "MAVEN_OPTS", "MAVEN_PROJECTBASEDIR"):
                    environment.pop(key, None)
                result = subprocess.run(
                    maven_command(executable, arguments),
                    cwd=folder,
                    env=environment,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=90,
                )
        finally:
            server.shutdown()
            worker.join(timeout=5)
    success = result.returncode == 0
    passed = len(attempts) == expected_attempts and success == expected_success
    return {
        "name": name,
        "responses": attempts,
        "expected_attempts": expected_attempts,
        "expected_success": expected_success,
        "exit_code": result.returncode,
        "passed": passed,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "reports/maven-retries.json")
    args = parser.parse_args()
    raw = CONFIG.read_bytes()
    configuration(raw)
    executable = shutil.which("mvn")
    if not executable:
        parser.exit(1, "Maven is required; retry verification cannot be skipped\n")
    runtime = subprocess.run(
        maven_command(executable, ["--version"]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        timeout=30,
    ).stdout.strip()
    cases = [
        exercise(executable, raw, "transient_429", 429, 5, 6, True),
        exercise(executable, raw, "persistent_429", 429, 100, 9, False),
        exercise(executable, raw, "missing_artifact_404", 404, 100, 1, False),
        exercise(executable, raw, "unauthorized_401", 401, 100, 1, False),
    ]
    report = {
        "scope": "Real Maven against injected local repository responses; not remote availability or advisory acceptance",
        "configuration_sha256": hashlib.sha256(raw).hexdigest(),
        "maven_runtime": runtime,
        "source_sha256": {"scripts/verify_maven_retries.py": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        "source_unchanged": CONFIG.read_bytes() == raw,
        "interval_override_for_test_ms": 1,
        "interval_max_override_for_test_ms": 10,
        "retry_count_overridden": False,
        "cases": cases,
    }
    report["passed"] = report["source_unchanged"] and all(case["passed"] for case in cases)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, sort_keys=True))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
