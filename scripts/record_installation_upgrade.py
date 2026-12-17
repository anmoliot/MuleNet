"""Observe a local research upgrade without reading credentials or changing services."""

import argparse
import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = {"postgres", "redis", "kafka", "keycloak", "backend", "ml_service", "frontend", "migrate"}
PROTECTED = {"postgres", "redis", "kafka", "keycloak"}
IMAGES = {"backend": "mulenet/backend:local", "frontend": "mulenet/frontend:local", "ml_service": "mulenet/ml:local"}
INSPECT = (
    '{"id":{{json .Id}},"image_id":{{json .Image}},"state":{{json .State.Status}},'
    '"exit_code":{{json .State.ExitCode}},"health":{{json (index .State "Health")}},'
    '"mounts":{{json .Mounts}},"bindings":{{json .HostConfig.PortBindings}},'
    '"read_only":{{json .HostConfig.ReadonlyRootfs}},"user":{{json .Config.User}}}'
)


def docker(*args, input_text=None):
    result = subprocess.run(
        ["docker", *args], input=input_text, capture_output=True, text=True, check=False, timeout=60
    )
    if result.returncode:
        # Docker/psql errors can contain installation details; never print their raw output.
        raise RuntimeError(f"Docker {args[0]} observation failed with exit code {result.returncode}")
    return result.stdout.strip()


def fingerprints_sql(audit_cutoff):
    if audit_cutoff is not None and (type(audit_cutoff) is not int or not 0 <= audit_cutoff < 2**63):
        raise ValueError("Invalid witnessed audit cutoff")
    cutoff = "9223372036854775807" if audit_cutoff is None else str(audit_cutoff)
    tables = {
        "ledger": (
            "platform_ledger",
            "tenant,transaction_id,source_account,target_account,event_time,payload_hash,payload",
            "tenant,transaction_id",
            "TRUE",
        ),
        "decisions": (
            "platform_decisions",
            "decision_id,tenant,transaction_id,account_id,as_of,result,created_at",
            "decision_id",
            "TRUE",
        ),
        "audit_prefix": (
            "platform_audit",
            "tenant,sequence,previous_hash,entry_hash,payload",
            "tenant,sequence",
            f"sequence<={cutoff}",
        ),
    }
    expressions = []
    for name, (table, columns, ordering, where) in tables.items():
        expressions.append(
            f"'{name}',(SELECT json_build_object('rows',count(*),'sha256',"
            f"encode(sha256(convert_to(coalesce(string_agg(row_to_json(r)::text,E'\\n' ORDER BY {ordering}),''),'UTF8')),'hex')) "
            f"FROM (SELECT {columns} FROM {table} WHERE {where}) r)"
        )
    return (
        "SELECT json_build_object('tenants',(SELECT coalesce(json_agg(tenant ORDER BY tenant),'[]') FROM platform_tenants),"
        "'audit_cutoff',(SELECT coalesce(max(sequence),0) FROM platform_audit),"
        "'migrations',(SELECT json_agg(json_build_object('version',version,'success',success) ORDER BY installed_rank) FROM flyway_schema_history),"
        "'ledger_unsequenced',(SELECT count(*) FROM platform_ledger l WHERE to_jsonb(l)->>'observation_sequence'='0'),"
        + ",".join(expressions)
        + ");"
    )


def source_hashes():
    paths = [p for p in (ROOT / "backend/src").rglob("*") if p.is_file()]
    paths += [p for p in (ROOT / "frontend/src").rglob("*") if p.is_file()]
    paths += [p for p in (ROOT / "contracts").rglob("*") if p.is_file()]
    paths += [p for p in (ROOT / "ml_service").rglob("*.py") if p.is_file()]
    paths += [
        ROOT / name
        for name in (
            "backend/Dockerfile",
            "backend/pom.xml",
            "backend/.mvn/maven.config",
            "frontend/Dockerfile",
            "frontend/nginx.conf",
            "frontend/nginx-main.conf",
            "frontend/start-nginx.sh",
            "frontend/package-lock.json",
            "ml_service/Dockerfile",
            "ml_service/serving.py",
            "ml_service/runtime-packages.lock",
            "pyproject.toml",
            "uv.lock",
            "docker-compose.yml",
            "docker-compose.oidc.yml",
            "KeycloakRealm.json",
            "scripts/record_installation_upgrade.py",
        )
    ]
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def check_services(services):
    if set(services) != SERVICES:
        raise ValueError("Expected exactly the existing local Compose services")
    for name, state in services.items():
        if name == "migrate":
            if state["state"] != "exited" or state["exit_code"] != 0:
                raise ValueError("Schema migration did not exit successfully")
        elif state["state"] != "running" or (state.get("health") or {}).get("Status", "healthy") != "healthy":
            raise ValueError("A required service is not healthy and running")
        for bindings in (state.get("bindings") or {}).values():
            if any(binding["HostIp"] not in {"127.0.0.1", "::1"} for binding in bindings or []):
                raise ValueError("Installation is not loopback-only")
    if services["ml_service"].get("bindings"):
        raise ValueError("ML service must not have published ports")
    if any(not services[name]["read_only"] for name in IMAGES):
        raise ValueError("Application roots must remain read-only")


def compare(before, after):
    if not before.get("passed") or before.get("phase") != "before":
        raise ValueError("An original passing before-upgrade receipt is required")
    if before["source_sha256"] != after["source_sha256"]:
        raise ValueError("Deployment source changed between observations")
    for name in PROTECTED:
        if before["services"][name]["id"] != after["services"][name]["id"]:
            raise ValueError("A persistent service was replaced rather than preserved")
    for name in ("postgres", "keycloak", "ml_service"):
        if before["services"][name]["mounts"] != after["services"][name]["mounts"]:
            raise ValueError("Persistent data or serving-registry mounts changed")
    for key in ("tenants", "ledger", "decisions", "audit_prefix"):
        if before["database"][key] != after["database"][key]:
            raise ValueError("Previously observed immutable database contents changed")
    migrations = after["database"]["migrations"]
    if not migrations or migrations[-1]["version"] != "6" or any(not row["success"] for row in migrations):
        raise ValueError("The observation-order schema was not successfully installed")
    if before["database"]["migrations"][-1]["version"] == "5":
        if after["database"]["ledger_unsequenced"] != before["database"]["ledger"]["rows"]:
            raise ValueError("Historical ledger rows did not retain the explicit unsequenced baseline")
    if after["services"]["backend"]["image_id"] == before["services"]["backend"]["image_id"]:
        raise ValueError("Backend image was not upgraded")
    if any(after["services"][name]["image_id"] != after["expected_image_ids"][name] for name in IMAGES):
        raise ValueError("A running application does not use its selected built image")


def observe(baseline=None):
    before_sources = source_hashes()
    names = docker("ps", "-a", "--filter", "label=com.docker.compose.project=mulenet", "--format", "{{.Names}}")
    services = {}
    for name in names.splitlines():
        service = docker("inspect", "--format", '{{index .Config.Labels "com.docker.compose.service"}}', name)
        if service in services:
            raise ValueError("Ambiguous duplicate Compose service")
        services[service] = json.loads(docker("inspect", "--format", INSPECT, name))
    check_services(services)
    cutoff = baseline["database"]["audit_cutoff"] if baseline else None
    sql = fingerprints_sql(cutoff)
    database = json.loads(
        docker(
            "exec",
            "-i",
            services["postgres"]["id"],
            "sh",
            "-c",
            'exec psql -X -qAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"',
            input_text=sql,
        )
    )
    if database["tenants"] not in ([], ["demo"]):
        raise ValueError("Recorder is limited to the local demo research tenant")
    images = {name: docker("image", "inspect", "--format", "{{.Id}}", image) for name, image in IMAGES.items()}
    report = {
        "phase": "after" if baseline else "before",
        "recorded_at": datetime.now(UTC).isoformat(),
        "services": services,
        "database": database,
        "expected_image_ids": images,
        "source_sha256": before_sources,
        "scope": "Local research upgrade observations; not artifact publisher attestation, vulnerability freedom, authenticated workflow or public deployment",
        "credentials_read_or_changed": False,
        "public_internet_deployment": False,
        "mutable_decision_review_fields_excluded": True,
    }
    if source_hashes() != before_sources:
        raise ValueError("Observation source changed while running")
    if baseline:
        compare(baseline, report)
    return dict(report, source_unchanged_during_run=True, passed=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        baseline = json.loads(args.baseline.read_bytes()) if args.baseline else None
        report = observe(baseline)
        if args.baseline:
            report["baseline_sha256"] = hashlib.sha256(args.baseline.read_bytes()).hexdigest()
    except (ValueError, KeyError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        report = {
            "passed": False,
            "scope": "Upgrade observation failed; prior results are not reused",
            "reason": str(error),
        }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("passed", "scope", "reason") if k in report}, sort_keys=True))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
