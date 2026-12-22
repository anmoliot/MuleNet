"""Provision an isolated, explicitly simulated research demo without installation fallbacks."""

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import yaml
from dotenv import dotenv_values
from filelock import FileLock

ROOT = Path(__file__).resolve().parents[1]
SERVICES = {"postgres", "redis", "kafka", "migrate", "backend", "ml_service", "frontend"}
ML_HEALTH = (
    "import json,urllib.request; "
    "response=urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=2); "
    "assert json.load(response)=={'status':'alive'}"
)


def names(run_id):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", run_id):
        raise ValueError("Demo run id must be lowercase letters/digits/hyphens, at most 40 characters")
    return f"mulenet-demo-{run_id}", f"demo-{run_id}"


def select_port(requested=None):
    if requested is not None and (type(requested) is not int or not 1024 <= requested <= 65535):
        raise ValueError("Demo port must be an unprivileged TCP port")
    for port in [requested] if requested is not None else range(3000, 3100):
        with socket.socket() as connection:
            try:
                connection.bind(("127.0.0.1", port))
            except OSError:
                if requested is not None:
                    raise ValueError("Requested demo port is already occupied") from None
                continue
            return port
    raise RuntimeError("No free loopback demo port in the declared search range")


def compose_document(base, run_id, port, registry):
    project, _ = names(run_id)
    if set(base.get("services", {})) != SERVICES or set(base.get("volumes", {})) != {"postgres_data"}:
        raise ValueError("Review changed base services/volumes before generating a demo")
    if set(base.get("networks", {})) != {"backplane", "gateway"} or any(
        value.get("external") or value.get("name") for value in [*base["volumes"].values(), *base["networks"].values()]
    ):
        raise ValueError("Demo must not reuse externally named data volumes or networks")
    document = copy.deepcopy(base)
    document["name"] = project
    for name, service in document["services"].items():
        if any(
            service.get(key)
            for key in (
                "container_name",
                "network_mode",
                "privileged",
                "env_file",
                "volumes_from",
                "extends",
                "external_links",
                "pid",
                "ipc",
            )
        ):
            raise ValueError("Demo cannot inherit host access, fixed container names or external configuration")
        if name not in {"backend", "frontend"} and service.get("ports"):
            raise ValueError("Only the demo frontend may publish a port")
        if name in {"backend", "ml_service", "frontend"} and not (
            service.get("read_only") is True
            and service.get("cap_drop") == ["ALL"]
            and "no-new-privileges:true" in service.get("security_opt", [])
        ):
            raise ValueError("Demo application runtime restrictions must not be weakened")
        service["labels"] = {"io.mulenet.demo": run_id}
    for name, image in (("backend", "backend"), ("migrate", "backend"), ("ml_service", "ml"), ("frontend", "frontend")):
        document["services"][name]["image"] = f"mulenet/{image}:demo-{run_id}"
    backend = document["services"]["backend"]
    backend["ports"] = []
    backend["environment"]["SPRING_PROFILES_ACTIVE"] = "platform,demo"
    backend["environment"]["MULENET_CORS_ORIGINS"] = f"http://localhost:{port},http://127.0.0.1:{port}"
    backend["environment"]["MULENET_OIDC_ISSUER"] = ""
    document["services"]["frontend"]["ports"] = [f"127.0.0.1:{port}:8080"]
    document["services"]["frontend"]["environment"]["MULENET_OIDC_BROWSER_ORIGIN"] = ""
    ml = document["services"]["ml_service"]
    ml["volumes"] = [f"{registry.as_posix()}:/registry:ro"]
    ml["environment"]["MULENET_ALLOW_SYNTHETIC"] = "true"
    return document


def recipe_hashes():
    paths = [
        p
        for folder in ("backend/src", "frontend/src", "contracts")
        for p in (ROOT / folder).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    ]
    paths += list((ROOT / "ml_service").rglob("*.py"))
    paths += [
        ROOT / name
        for name in (
            "Makefile",
            "docker-compose.yml",
            "database/init-runtime.sh",
            "backend/Dockerfile",
            "backend/pom.xml",
            "backend/.mvn/maven.config",
            "frontend/Dockerfile",
            "frontend/nginx.conf",
            "frontend/nginx-main.conf",
            "frontend/start-nginx.sh",
            "frontend/package.json",
            "frontend/package-lock.json",
            "frontend/index.html",
            "frontend/vite.config.js",
            "frontend/scripts/build-console-manifest.mjs",
            "frontend/scripts/probe-demo.mjs",
            "scripts/bootstrap_secrets.py",
            "scripts/protect_demo_credentials.ps1",
            "scripts/verify_ml_image.py",
            "scripts/demo.py",
            "ml_service/Dockerfile",
            "ml_service/runtime-packages.lock",
            "pyproject.toml",
            "uv.lock",
        )
    ]
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(paths))}


def redact(text, secrets):
    for secret in sorted(set(secrets), key=len, reverse=True):
        if len(secret) >= 16:
            text = text.replace(secret, "[REDACTED]")
    return re.sub(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b", "[REDACTED JWT]", text)


def windows_acl_required(path):
    return os.name == "nt" or bool(
        os.environ.get("WSL_DISTRO_NAME") and re.match(r"^/mnt/[a-z]/", path.resolve().as_posix())
    )


class Demo:
    def __init__(self, run_id, epochs, browser=False):
        self.project, self.report_id = names(run_id)
        if not 1 <= epochs <= 30:
            raise ValueError("Demo epochs must be between 1 and 30")
        self.run_id, self.epochs, self.browser = run_id, epochs, browser
        self.home = ROOT / ".tools/demo" / run_id
        self.output = ROOT / "reports/runs" / self.report_id
        self.registry = ROOT / "artifacts" / self.report_id
        self.config = self.home / "compose.json"
        self.env_file = self.home / "private.env"
        self.state_file = self.home / "state.json"
        for path in (self.home, self.registry):
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError("Demo workspace must not be a symlink")
        self.environment = dict(os.environ)
        self.secrets = []
        self.stage = "preflight"
        self.logged_stage = None
        self.credential_permissions = None

    def command(self, args, *, input_text=None, check=True, timeout=1800):
        if self.logged_stage != self.stage:
            print(f"demo stage: {self.stage}", flush=True)
            self.logged_stage = self.stage
        result = subprocess.run(
            args,
            cwd=ROOT,
            env=self.environment,
            input=input_text,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (self.home / "commands.log").open("a", encoding="utf-8") as log:
            log.write(
                redact(f"[{self.stage}] {' '.join(map(str, args))}\n{result.stdout}\n{result.stderr}\n", self.secrets)
            )
        if check and result.returncode:
            raise RuntimeError(f"Demo {self.stage} failed; inspect the sanitized private commands.log")
        return result

    def compose(self, *args, **kwargs):
        return self.command(
            [
                "docker",
                "compose",
                "--project-directory",
                str(ROOT),
                "--env-file",
                str(self.env_file),
                "-p",
                self.project,
                "-f",
                str(self.config),
                *args,
            ],
            **kwargs,
        )

    def load_environment(self):
        values = dotenv_values(self.env_file)
        required = {
            "POSTGRES_PASSWORD",
            "MULENET_DB_PASSWORD",
            "REDIS_PASSWORD",
            "MULENET_SERVICE_SECRET",
            "MULENET_STREAM_SECRET",
            "MULENET_INGESTION_SECRET",
            "MULENET_TOKEN_KEY",
            "MULENET_ENCRYPTION_KEY",
            "MULENET_DEMO_JWT_SECRET",
        } | {f"MULENET_DEMO_{role}_PASSWORD" for role in ("ADMIN", "ANALYST", "SUPERVISOR", "AUDITOR")}
        if not required <= values.keys() or any(not isinstance(value, str) for value in values.values()):
            raise ValueError("Generated demo environment is missing required values")
        if any(
            not isinstance(value, str) or not value
            for key, value in values.items()
            if "PASSWORD" in key or "SECRET" in key
        ):
            raise ValueError("Generated demo credentials are incomplete")
        if values.get("SPRING_PROFILES_ACTIVE") != "platform,demo" or values.get("MULENET_ALLOW_SYNTHETIC") != "true":
            raise ValueError("Private environment is not explicitly simulated")
        self.secrets = [value for value in values.values() if value]
        self.environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("MULENET_", "COMPOSE_")) and key not in values
        }
        self.environment.update(values)
        self.environment.update(
            OS_PATCH_EPOCH=datetime.now(UTC).date().isoformat(), PYTHONPATH=str(ROOT / "ml_service")
        )
        return values

    def protect_environment(self):
        self.stage = "credential-permissions"
        if windows_acl_required(self.env_file):
            shell = shutil.which("powershell.exe")
            if shell is None:
                raise RuntimeError("Windows-backed credentials require Windows PowerShell on PATH for ACL protection")
            paths = [ROOT / "scripts/protect_demo_credentials.ps1", self.env_file]
            converted = [
                str(path) if os.name == "nt" else self.command(["wslpath", "-w", str(path)]).stdout.strip()
                for path in paths
            ]
            result = self.command(
                [
                    shell,
                    "-NoProfile",
                    "-NonInteractive",
                    "-WindowStyle",
                    "Hidden",
                    "-File",
                    converted[0],
                    "-Path",
                    converted[1],
                ]
            )
            permissions = json.loads(result.stdout)
            if permissions != {
                "passed": True,
                "kind": "windows_acl",
                "owner_and_system_only": True,
                "contents_read": False,
            }:
                raise ValueError("Windows credential ACL verification did not pass")
        else:
            self.env_file.chmod(0o600)
            if self.env_file.stat().st_mode & 0o777 != 0o600:
                raise ValueError("Owner-only credential permissions were not established")
            permissions = {"passed": True, "kind": "posix_mode", "owner_only": True, "contents_read": False}
        self.credential_permissions = permissions

    def require_owned_project(self):
        result = self.command(
            [
                "docker",
                "ps",
                "--all",
                "--filter",
                f"label=com.docker.compose.project={self.project}",
                "--format",
                '{{.Label "io.mulenet.demo"}}',
            ]
        )
        if any(line != self.run_id for line in result.stdout.splitlines()):
            raise ValueError("An unrelated container occupies the demo project; it was not modified")

    def initialize(self, requested_port):
        sources = recipe_hashes()
        if (
            self.env_file.exists()
            or self.registry.exists()
            or self.config.exists()
            or (self.home / "training-data.json").exists()
        ):
            raise FileExistsError("Partial demo artifacts exist; preserve them and select a new RUN_ID")
        self.stage = "bootstrap"
        self.command([sys.executable, "scripts/bootstrap_secrets.py", "--demo", "--out", str(self.env_file)])
        self.protect_environment()
        self.load_environment()
        port = select_port(requested_port)
        document = compose_document(
            yaml.safe_load((ROOT / "docker-compose.yml").read_text()), self.run_id, port, self.registry
        )
        self.config.write_text(json.dumps(document, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        data = self.home / "training-data.json"
        self.stage = "simulation"
        self.command(
            [
                sys.executable,
                "-m",
                "simulation.generator",
                "--allow-synthetic",
                "--components",
                "6",
                "--accounts-per-component",
                "10",
                "--days",
                "18",
                "--noise-events-per-day",
                "2",
                "--out",
                str(data),
                "--cashout-ledger",
                str(data.with_suffix(".cashouts.json")),
            ]
        )
        self.stage = "training"
        self.command(
            [
                sys.executable,
                "-m",
                "training.experiment",
                "--dataset",
                "sim",
                "--split",
                "temporal",
                "--data",
                str(data),
                "--out",
                str(self.registry / "candidate"),
                "--report",
                str(self.output / "training-sim-temporal.json"),
                "--epochs",
                str(self.epochs),
                "--allow-synthetic",
            ]
        )
        self.stage = "evaluation"
        self.command(
            [
                sys.executable,
                "-m",
                "eval.run_eval",
                "--dataset",
                "sim",
                "--split",
                "temporal",
                "--data",
                str(data),
                "--models",
                str(self.registry / "candidate"),
                "--out",
                str(self.output / "metrics-sim-temporal.json"),
                "--allow-synthetic",
            ]
        )
        self.stage = "registry"
        self.command(
            [
                sys.executable,
                "-m",
                "model_registry",
                "init",
                "--root",
                str(self.registry),
                "--version",
                "candidate",
                "--allow-synthetic",
            ]
        )
        state = {
            "project": self.project,
            "port": port,
            "epochs": self.epochs,
            "source_sha256": sources,
            "config_sha256": hashlib.sha256(self.config.read_bytes()).hexdigest(),
            "environment_sha256": hashlib.sha256(self.env_file.read_bytes()).hexdigest(),
            "model_manifest_sha256": hashlib.sha256(
                (self.registry / "candidate/manifest.json").read_bytes()
            ).hexdigest(),
        }
        if sources != recipe_hashes():
            raise ValueError("Source changed during demo training/evaluation; select a new RUN_ID")
        self.state_file.write_text(json.dumps(state, sort_keys=True) + "\n", encoding="utf-8")
        return state

    def checked_state(self, *, current_source=True):
        state = json.loads(self.state_file.read_bytes())
        if (
            state["project"] != self.project
            or state["config_sha256"] != hashlib.sha256(self.config.read_bytes()).hexdigest()
        ):
            raise ValueError("Demo ownership/configuration differs from its recorded state")
        if current_source and state["environment_sha256"] != hashlib.sha256(self.env_file.read_bytes()).hexdigest():
            raise ValueError("Demo credentials changed; rotate deliberately, not through automatic startup")
        if current_source and state["epochs"] != self.epochs:
            raise ValueError("Demo training configuration changed; select a new RUN_ID")
        if current_source and state["source_sha256"] != recipe_hashes():
            raise ValueError("Demo source changed; preserve this installation and select a new RUN_ID")
        if current_source and (
            state["model_manifest_sha256"]
            != hashlib.sha256((self.registry / "candidate/manifest.json").read_bytes()).hexdigest()
        ):
            raise ValueError("Demo model manifest changed; no retraining fallback is allowed")
        if current_source:
            self.protect_environment()
        self.load_environment()
        self.require_owned_project()
        return state

    def verify_model(self):
        self.stage = "model-verification"
        self.command(
            [
                sys.executable,
                "-c",
                "from model_registry import ModelRegistry; import sys; ModelRegistry(sys.argv[1],allow_synthetic=True).active",
                str(self.registry),
            ]
        )

    def wait_ready(self):
        self.stage = "model-readiness"
        for _ in range(90):
            result = self.compose(
                "exec", "-T", "ml_service", "/app/.venv/bin/python", "-c", ML_HEALTH, check=False, timeout=15
            )
            if result.returncode == 0:
                return
            time.sleep(2)
        raise RuntimeError("Verified model service did not become ready; no degraded demo is accepted")

    def probe(self, state):
        self.stage = "live-probe"
        values = self.load_environment()
        fixture = {
            "origin": f"http://localhost:{state['port']}",
            "allow_synthetic": True,
            "passwords": {role: values[f"MULENET_DEMO_{role.upper()}_PASSWORD"] for role in ("admin", "analyst")},
            "browser": self.browser,
            "report_id": self.report_id,
        }
        result = self.command(
            ["node", "frontend/scripts/probe-demo.mjs"], input_text=json.dumps(fixture), timeout=300, check=False
        )
        report = json.loads(result.stdout)
        (self.output / "demo-probe.json").write_text(
            json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
        if result.returncode or report.get("passed") is not True:
            raise RuntimeError("Live demo probe did not pass")
        return report

    def run(self, action, requested_port=None):
        if action in {"verify", "down"} and not self.state_file.is_file():
            raise FileNotFoundError("No owned demo state; verification/shutdown never creates an installation")
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.output.mkdir(parents=True, exist_ok=True)
        self.command(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=30)
        self.require_owned_project()
        if action == "down":
            self.checked_state(current_source=False)
            self.stage = "shutdown"
            self.compose("down", timeout=120)
            return {"passed": True, "action": action, "project": self.project, "volumes_removed": False}
        state = self.checked_state() if self.state_file.exists() else self.initialize(requested_port)
        if requested_port is not None and requested_port != state["port"]:
            raise ValueError("Existing demo port is immutable; use a new RUN_ID")
        self.verify_model()
        if action == "up":
            self.stage = "build"
            self.compose("build", "backend", "ml_service", "frontend")
            self.stage = "image-verification"
            self.command(
                [
                    sys.executable,
                    "scripts/verify_ml_image.py",
                    "--image",
                    f"mulenet/ml:demo-{self.run_id}",
                    "--out",
                    str(self.output / "ml-image.json"),
                ]
            )
            self.stage = "startup"
            self.compose("up", "--detach", "--no-build", "--wait", "--wait-timeout", "180", timeout=240)
        self.wait_ready()
        probe = self.probe(state)
        if state["source_sha256"] != recipe_hashes():
            raise ValueError("Source changed during demo startup/verification")
        return {
            "passed": True,
            "action": action,
            "project": self.project,
            "website": probe["website"],
            "data_provenance": "synthetic",
            "browser_verified": probe["browser_verified"],
            "source_sha256": state["source_sha256"],
            "model_manifest_sha256": state["model_manifest_sha256"],
            "credentials_file": self.env_file.relative_to(ROOT).as_posix(),
            "credentials_printed": False,
            "credential_permissions": self.credential_permissions,
            "external_intervention": False,
            "scope": "Isolated local synthetic usability; not fraud effectiveness, full benchmark, OIDC or production deployment",
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("up", "verify", "down"))
    parser.add_argument("--allow-synthetic", action="store_true")
    parser.add_argument("--run-id", default="repro-v1")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--port", type=int)
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    if args.action != "down" and not args.allow_synthetic:
        parser.error("Demo startup and verification require explicit --allow-synthetic")
    demo = Demo(args.run_id, args.epochs, args.browser)
    demo.home.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        with FileLock(str(demo.home.with_suffix(".lock")), timeout=0):
            report = demo.run(args.action, args.port)
    except (
        ValueError,
        KeyError,
        TypeError,
        RuntimeError,
        OSError,
        subprocess.SubprocessError,
        KeyboardInterrupt,
    ) as error:
        report = {
            "passed": False,
            "action": args.action,
            "stage": demo.stage,
            "error_type": type(error).__name__,
            "reason": "Demo failed; no substitute model, data or prior receipt was used",
            "data_provenance": "synthetic",
        }
    demo.output.mkdir(parents=True, exist_ok=True)
    (demo.output / f"demo-{args.action}.json").write_text(
        json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({key: value for key, value in report.items() if key != "source_sha256"}, sort_keys=True))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
