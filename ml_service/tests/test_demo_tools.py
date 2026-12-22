import copy
import json
import socket
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from test_platform_tools import module

ROOT = Path(__file__).resolve().parents[2]


def test_demo_compilation_isolated_private_and_does_not_mutate_base(tmp_path):
    demo = module("demo")
    base = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    original = copy.deepcopy(base)
    result = demo.compose_document(base, "unit-proof", 3017, tmp_path / "registry")
    assert base == original
    assert result["name"] == "mulenet-demo-unit-proof"
    assert result["services"]["backend"]["ports"] == []
    assert result["services"]["frontend"]["ports"] == ["127.0.0.1:3017:8080"]
    assert result["services"]["backend"]["environment"]["SPRING_PROFILES_ACTIVE"] == "platform,demo"
    assert (
        result["services"]["backend"]["environment"]["MULENET_CORS_ORIGINS"]
        == "http://localhost:3017,http://127.0.0.1:3017"
    )
    assert result["services"]["ml_service"]["environment"]["MULENET_ALLOW_SYNTHETIC"] == "true"
    assert result["services"]["ml_service"]["volumes"] == [f"{(tmp_path / 'registry').as_posix()}:/registry:ro"]
    assert result["services"]["backend"]["image"] != base["services"]["backend"]["image"]
    for field, value in (("name", "existing-installation-data"), ("external", True)):
        changed = copy.deepcopy(base)
        changed["volumes"]["postgres_data"][field] = value
        with pytest.raises(ValueError, match="reuse"):
            demo.compose_document(changed, "unit-proof", 3017, tmp_path)
    changed = copy.deepcopy(base)
    changed["services"]["ml_service"]["ports"] = ["8000:8000"]
    with pytest.raises(ValueError, match="Only"):
        demo.compose_document(changed, "unit-proof", 3017, tmp_path)
    for field, value in (("network_mode", "host"), ("env_file", ".env"), ("read_only", False)):
        changed = copy.deepcopy(base)
        changed["services"]["backend"][field] = value
        with pytest.raises(ValueError):
            demo.compose_document(changed, "unit-proof", 3017, tmp_path)


def test_demo_identifiers_ports_and_unrelated_projects_are_refused():
    demo = module("demo")
    for run_id in ("../escape", "UpperCase", "with_space", "x" * 41, ""):
        with pytest.raises(ValueError):
            demo.names(run_id)
    for port in (0, 80, 65536, True):
        with pytest.raises(ValueError):
            demo.select_port(port)
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 0))
        with pytest.raises(ValueError, match="occupied"):
            demo.select_port(occupied.getsockname()[1])
    instance = demo.Demo("unit-proof", 2)
    instance.command = lambda *args, **kwargs: SimpleNamespace(stdout="another-run\n")
    with pytest.raises(ValueError, match="unrelated"):
        instance.require_owned_project()


def test_demo_requires_explicit_simulation_before_touching_any_installation():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/demo.py"), "up", "--run-id", "refuse-no-flag"],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0 and "--allow-synthetic" in result.stderr
    assert not (ROOT / ".tools/demo/refuse-no-flag").exists()


def test_demo_private_environment_overrides_inherited_installation_without_printing(tmp_path, monkeypatch):
    demo = module("demo")
    private = tmp_path / "private.env"
    generated = subprocess.run(
        [sys.executable, str(ROOT / "scripts/bootstrap_secrets.py"), "--demo", "--out", str(private)],
        capture_output=True,
        text=True,
    )
    assert generated.returncode == 0
    monkeypatch.setenv("MULENET_SERVICE_SECRET", "unrelated-installation-value")
    monkeypatch.setenv("MULENET_REGISTRY_DIR", "unrelated-registry")
    instance = demo.Demo("unit-proof", 2)
    instance.env_file = private
    values = instance.load_environment()
    assert instance.environment["MULENET_SERVICE_SECRET"] == values["MULENET_SERVICE_SECRET"]
    assert instance.environment["MULENET_SERVICE_SECRET"] != "unrelated-installation-value"
    assert "MULENET_REGISTRY_DIR" not in instance.environment
    assert values["MULENET_DEMO_ADMIN_PASSWORD"] not in generated.stdout
    safe = demo.redact("password=" + values["MULENET_DEMO_ADMIN_PASSWORD"], instance.secrets)
    assert values["MULENET_DEMO_ADMIN_PASSWORD"] not in safe
    private.write_text(private.read_text().replace("MULENET_DEMO_ADMIN_PASSWORD=", "REMOVED_PASSWORD="))
    with pytest.raises(ValueError, match="missing"):
        instance.load_environment()


def test_demo_existing_state_never_retrains_tampered_models_or_rotates_secrets(tmp_path, monkeypatch):
    demo = module("demo")
    instance = demo.Demo("unit-proof", 2)
    instance.state_file = tmp_path / "state.json"
    instance.config = tmp_path / "compose.json"
    instance.env_file = tmp_path / "private.env"
    instance.registry = tmp_path / "registry"
    (instance.registry / "candidate").mkdir(parents=True)
    manifest = instance.registry / "candidate/manifest.json"
    manifest.write_text("{}")
    instance.config.write_text("{}")
    instance.env_file.write_text("private-env")

    def digest(path):
        return demo.hashlib.sha256(path.read_bytes()).hexdigest()

    state = {
        "project": instance.project,
        "epochs": 2,
        "config_sha256": digest(instance.config),
        "environment_sha256": digest(instance.env_file),
        "model_manifest_sha256": digest(manifest),
        "source_sha256": {"source": "recipe"},
    }
    instance.state_file.write_text(json.dumps(state))
    monkeypatch.setattr(demo, "recipe_hashes", lambda: {"source": "recipe"})
    instance.load_environment = lambda: None
    instance.protect_environment = lambda: None
    instance.require_owned_project = lambda: None
    assert instance.checked_state() == state
    manifest.write_text("tampered")
    with pytest.raises(ValueError, match="manifest"):
        instance.checked_state()
    manifest.write_text("{}")
    instance.env_file.write_text("changed")
    with pytest.raises(ValueError, match="credentials"):
        instance.checked_state()
    assert instance.checked_state(current_source=False) == state
    manifest.unlink()
    assert instance.checked_state(current_source=False) == state


def test_demo_verify_does_not_bootstrap_a_missing_installation(tmp_path):
    demo = module("demo")
    instance = demo.Demo("unit-proof", 2)
    instance.state_file = tmp_path / "missing.json"
    instance.command = lambda *args, **kwargs: pytest.fail("Missing verification state must be refused before Docker")
    with pytest.raises(FileNotFoundError, match="never creates"):
        instance.run("verify")


def test_demo_windows_credentials_require_the_scoped_permission_helper(monkeypatch):
    demo = module("demo")
    instance = demo.Demo("unit-proof", 2)
    monkeypatch.setattr(demo, "windows_acl_required", lambda path: True)
    monkeypatch.setattr(demo.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError, match="ACL protection"):
        instance.protect_environment()
    calls = []

    def command(args):
        calls.append(args)
        if args[0] == "wslpath":
            return SimpleNamespace(stdout=args[-1])
        return SimpleNamespace(
            stdout=json.dumps(
                {"passed": True, "kind": "windows_acl", "owner_and_system_only": True, "contents_read": False}
            )
        )

    monkeypatch.setattr(demo.shutil, "which", lambda name: "powershell.exe")
    instance.command = command
    instance.protect_environment()
    assert instance.credential_permissions["owner_and_system_only"] is True
    assert calls[-1][-2:] == ["-Path", str(instance.env_file)]
    assert "protect_demo_credentials.ps1" in calls[-1][calls[-1].index("-File") + 1]
