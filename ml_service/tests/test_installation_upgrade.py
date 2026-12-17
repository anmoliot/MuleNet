import copy
import importlib.util
from pathlib import Path

import pytest


def recorder():
    path = Path(__file__).resolve().parents[2] / "scripts/record_installation_upgrade.py"
    spec = importlib.util.spec_from_file_location("record_installation_upgrade", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture(module):
    state = {
        "passed": True,
        "phase": "before",
        "source_sha256": {"source": "hash"},
        "services": {
            name: {
                "id": name,
                "image_id": name,
                "state": "running",
                "exit_code": 0,
                "health": None,
                "mounts": [],
                "bindings": {},
                "read_only": True,
            }
            for name in module.SERVICES
        },
        "database": {
            "tenants": ["demo"],
            "ledger": {"rows": 2, "sha256": "ledger"},
            "decisions": {"rows": 4, "sha256": "decisions"},
            "audit_prefix": {"sha256": "audit"},
            "migrations": [{"version": "5", "success": True}],
        },
    }
    state["services"]["migrate"]["state"] = "exited"
    after = copy.deepcopy(state)
    after["database"].update(migrations=[{"version": "6", "success": True}], ledger_unsequenced=2)
    after["services"]["backend"]["image_id"] = "new-backend"
    after["expected_image_ids"] = {name: after["services"][name]["image_id"] for name in module.IMAGES}
    return state, after


def test_upgrade_comparison_requires_preserved_evidence_and_selected_running_image():
    module = recorder()
    before, after = fixture(module)
    module.check_services(before["services"])
    module.compare(before, after)
    for group, key, value in (
        ("database", "ledger", {"rows": 2, "sha256": "changed"}),
        ("database", "decisions", {"rows": 4, "sha256": "changed"}),
        ("database", "audit_prefix", {"sha256": "changed"}),
        ("database", "ledger_unsequenced", 1),
        ("database", "migrations", [{"version": "5", "success": True}]),
        ("database", "migrations", [{"version": "6", "success": False}]),
        ("source_sha256", "source", "changed"),
        ("expected_image_ids", "backend", "stale-selected-image"),
    ):
        changed = copy.deepcopy(after)
        changed[group][key] = value
        with pytest.raises(ValueError):
            module.compare(before, changed)
    for name in module.PROTECTED:
        changed = copy.deepcopy(after)
        changed["services"][name]["id"] = "replaced"
        with pytest.raises(ValueError, match="persistent service"):
            module.compare(before, changed)
    for name in ("postgres", "keycloak", "ml_service"):
        changed = copy.deepcopy(after)
        changed["services"][name]["mounts"] = [{"Source": "another-volume"}]
        with pytest.raises(ValueError, match="mounts changed"):
            module.compare(before, changed)


def test_upgrade_refuses_missing_services_public_bindings_failed_migration_and_mutable_roots():
    module = recorder()
    before, _ = fixture(module)
    for service, key, value in (
        ("migrate", "exit_code", 1),
        ("backend", "state", "exited"),
        ("frontend", "read_only", False),
        ("ml_service", "bindings", {"8000/tcp": []}),
        ("frontend", "bindings", {"8080/tcp": [{"HostIp": "0.0.0.0"}]}),
    ):
        changed = copy.deepcopy(before["services"])
        changed[service][key] = value
        with pytest.raises(ValueError):
            module.check_services(changed)
    missing = copy.deepcopy(before["services"])
    del missing["keycloak"]
    with pytest.raises(ValueError, match="exactly"):
        module.check_services(missing)


def test_fingerprints_are_read_only_and_reject_untrusted_cutoffs():
    module = recorder()
    for value in (None, 0, 10):
        sql = module.fingerprints_sql(value)
        assert sql.startswith("SELECT") and "sha256" in sql and "row_to_json" in sql
        assert "UPDATE " not in sql and "DELETE " not in sql
    for value in ("1; DROP TABLE platform_ledger", True, -1, 2**63):
        with pytest.raises(ValueError, match="cutoff"):
            module.fingerprints_sql(value)
