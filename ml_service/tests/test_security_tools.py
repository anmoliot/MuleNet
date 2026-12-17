import hashlib
import json
import re
import tomllib
from pathlib import Path

import httpx
from test_platform_tools import module


def test_deployment_secret_rule_detects_literals_not_environment_references():
    root = Path(__file__).resolve().parents[2]
    config = tomllib.loads((root / ".gitleaks.toml").read_text(encoding="utf-8"))
    rule = next(item for item in config["rules"] if item["id"] == "deployment-literal-secret")
    regex = re.compile(rule["regex"])
    fixture = "fixture-only-" + "x" * 24
    assert regex.search(f"  - key: PROVIDER_PASSWORD\n    value: {fixture}\n")
    assert not regex.search("  - key: PROVIDER_PASSWORD\n    value: ${PROVIDER_PASSWORD}\n")
    assert not regex.search("  - key: PROVIDER_PASSWORD\n    value: '${PROVIDER_PASSWORD}'\n")
    assert not regex.search(f"  - key: PUBLIC_LABEL\n    value: {fixture}\n")


def test_compose_build_refreshes_runtime_packages_with_current_utc_epoch():
    root = Path(__file__).resolve().parents[2]
    compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
    makefile = (root / "Makefile").read_text(encoding="utf-8")
    assert compose.count("OS_PATCH_EPOCH: ${OS_PATCH_EPOCH:?") == 2
    assert "OS_PATCH_EPOCH=$$(date -u +%F)" in makefile


def test_deserialization_gate_resolves_aliases_and_requires_weights_only():
    gate = module("check_unsafe_paths")
    assert gate.inspect("import pickle as p\np.load(f)", "test.py")
    assert gate.inspect("from joblib import load as read\nread(f)", "test.py")
    assert gate.inspect("import torch\ntorch.load(f)", "test.py")
    assert not gate.inspect("import torch\ntorch.load(f, weights_only=True)", "test.py")
    assert not gate.inspect("import yaml\nyaml.safe_load(f)", "test.py")


def test_tenant_profile_is_admin_only_and_preserves_existing_attributes():
    setup = module("configure_keycloak")
    current = {"attributes": [{"name": "username"}, {"name": "tenant", "permissions": {"edit": ["user"]}}]}

    def handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "test-only"})
        assert request.headers["Authorization"] == "Bearer test-only"
        if request.method == "PUT":
            current.clear()
            current.update(json.loads(request.content))
            return httpx.Response(204)
        return httpx.Response(200, json=current)

    with httpx.Client(base_url="http://localhost:8081", transport=httpx.MockTransport(handler)) as client:
        assert setup.configure(client, "fixture-admin", "fixture-password")["tenant_edit"] == "admin_only"
    assert next(item for item in current["attributes"] if item["name"] == "username") == {"name": "username"}
    assert next(item for item in current["attributes"] if item["name"] == "tenant")["permissions"] == {
        "view": ["admin"],
        "edit": ["admin"],
    }


def test_security_receipts_fail_closed_for_missing_and_vulnerable_scans(tmp_path):
    gate = module("security_gate")
    assert not gate.assess(tmp_path)["passed"]
    (tmp_path / "trivy-ml.json").write_text(
        json.dumps({"Results": [{"Vulnerabilities": [{"VulnerabilityID": "fixture"}]}]})
    )
    assert gate.assess(tmp_path)["checks"]["trivy-ml.json"] == "failed"
    (tmp_path / "trivy-ml.json").write_text("{}")
    assert gate.assess(tmp_path)["checks"]["trivy-ml.json"] == "missing_or_invalid"


def test_ml_scan_requires_current_matching_hardened_image(tmp_path, monkeypatch):
    gate = module("security_gate")
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    current = {}
    for name in (
        "ml_service/serving.py",
        "ml_service/Dockerfile",
        "ml_service/runtime-packages.lock",
        "uv.lock",
        "pyproject.toml",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture")
        current[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    scan = {"ArtifactName": "mulenet/ml:local", "Metadata": {"ImageID": "image"}, "Results": [{"Vulnerabilities": []}]}
    target = tmp_path / "trivy-ml.json"
    target.write_text(json.dumps(scan))
    assert gate.assess(tmp_path)["checks"]["trivy-ml.json"] == "missing_or_invalid"
    smoke = dict.fromkeys(
        (
            "pass",
            "source_unchanged_during_run",
            "read_only_verified",
            "tools_absent",
            "imports_verified",
            "no_new_privileges",
        ),
        True,
    )
    smoke.update(
        {
            "uid": 10001,
            "gid": 10001,
            "network": "none",
            "capabilities_dropped": "ALL",
            "image": "mulenet/ml:local",
            "image_id": "image",
            "source_sha256": current,
            "copied_source_sha256": current,
            "lock_sha256": current["ml_service/runtime-packages.lock"],
        }
    )
    receipt = tmp_path / "ml-image.json"
    receipt.write_text(json.dumps(smoke))
    assert gate.assess(tmp_path)["checks"]["trivy-ml.json"] == "passed"
    for key, value in (
        ("pass", False),
        ("source_unchanged_during_run", False),
        ("image_id", "other"),
        ("uid", 0),
        ("network", "bridge"),
        ("no_new_privileges", False),
        ("copied_source_sha256", {}),
        ("lock_sha256", "changed"),
    ):
        receipt.write_text(json.dumps(dict(smoke, **{key: value})))
        assert gate.assess(tmp_path)["checks"]["trivy-ml.json"] == "failed"
    receipt.write_text(json.dumps(smoke))
    (tmp_path / "ml_service/serving.py").write_text("changed")
    assert gate.assess(tmp_path)["checks"]["trivy-ml.json"] == "failed"


def test_platform_gate_rejects_passing_unit_only_receipt(tmp_path, monkeypatch):
    gate = module("security_gate")
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    source = tmp_path / "source.java"
    source.write_text("fixture")
    report = {
        "source_sha256": {"source.java": hashlib.sha256(source.read_bytes()).hexdigest()},
        "exit_code": 0,
        "source_unchanged_during_run": True,
        "passed": 1,
        "failed": 0,
        "skipped": 0,
        "cases": [{"class": "com.mulenet.api.platform.ReviewPolicyTest", "status": "passed"}],
    }
    path = tmp_path / "platform-tests.json"
    path.write_text(json.dumps(report))
    assert gate.assess(tmp_path)["checks"]["platform-tests.json"] == "failed"
    report["cases"] = [
        {"class": "com.mulenet.api.platform." + name, "status": "passed"}
        for name in (
            "PlatformIntegrationTest",
            "ClientContractTest",
            "PrivacyCodecTest",
            "ReviewPolicyTest",
            "SecurityBoundaryTest",
            "StageTelemetryTest",
        )
    ]
    report["passed"] = len(report["cases"])
    path.write_text(json.dumps(report))
    assert gate.assess(tmp_path)["checks"]["platform-tests.json"] == "passed"


def test_gitleaks_gate_requires_operator_rotation_attestation(tmp_path):
    gate = module("security_gate")
    report = tmp_path / "gitleaks-triage.json"
    scan = tmp_path / "gitleaks-history.json"
    scan.write_text("[]")
    digest = hashlib.sha256(scan.read_bytes()).hexdigest()
    report.write_text(
        json.dumps(
            {
                "untriaged": 0,
                "untriaged_findings": [],
                "provider_credential_rotation": {"attested_by_operator": False},
                "input_sha256": digest,
            }
        )
    )
    assert gate.assess(tmp_path)["checks"]["gitleaks-triage.json"] == "failed"
    report.write_text(
        json.dumps(
            {
                "untriaged": 0,
                "untriaged_findings": [],
                "provider_credential_rotation": {"attested_by_operator": True},
                "input_sha256": digest,
            }
        )
    )
    assert gate.assess(tmp_path)["checks"]["gitleaks-triage.json"] == "passed"
    scan.write_text("[{}]")
    assert gate.assess(tmp_path)["checks"]["gitleaks-triage.json"] == "failed"


def test_local_origins_pkce_and_logout_callbacks_are_aligned():
    from dotenv import dotenv_values

    root = Path(__file__).resolve().parents[2]
    realm = json.loads((root / "KeycloakRealm.json").read_bytes())
    assert realm["users"] == []
    client = next(item for item in realm["clients"] if item["clientId"] == "mulenet-ui")
    origins = set(dotenv_values(root / ".env.example")["MULENET_CORS_ORIGINS"].split(","))
    assert "http://127.0.0.1:5180" in origins
    assert set(client["webOrigins"]) == origins
    assert set(client["redirectUris"]) == {origin + "/auth/callback" for origin in origins}
    assert set(client["attributes"]["post.logout.redirect.uris"].split("##")) == {
        origin + "/auth/logout-callback" for origin in origins
    }
    assert client["attributes"]["pkce.code.challenge.method"] == "S256"
    assert "basic" in client["defaultClientScopes"]
    assert client["publicClient"] and not client["directAccessGrantsEnabled"] and not client["implicitFlowEnabled"]
    properties = (root / "backend/src/main/resources/application-platform.properties").read_text()
    assert (
        "mulenet.cors-origins=${MULENET_CORS_ORIGINS:"
        + ",".join(dotenv_values(root / ".env.example")["MULENET_CORS_ORIGINS"].split(","))
        + "}"
        in properties
    )


def test_frontend_image_gate_requires_clean_matching_smoke_image(tmp_path):
    gate = module("security_gate")
    assert gate.assess(tmp_path)["checks"]["trivy-frontend.json"] == "missing_or_invalid"
    (tmp_path / "frontend-image.json").write_text(json.dumps({"pass": True, "image_id": "fixture-image"}))
    scan = {
        "ArtifactName": "mulenet/frontend:local",
        "Metadata": {"ImageID": "fixture-image"},
        "Results": [{"Target": "fixture", "Vulnerabilities": []}],
    }
    target = tmp_path / "trivy-frontend.json"
    target.write_text(json.dumps(scan))
    assert gate.assess(tmp_path)["checks"]["trivy-frontend.json"] == "passed"
    scan["Metadata"]["ImageID"] = "different-image"
    target.write_text(json.dumps(scan))
    assert gate.assess(tmp_path)["checks"]["trivy-frontend.json"] == "failed"
    scan["Metadata"]["ImageID"] = "fixture-image"
    scan["Results"][0]["Vulnerabilities"] = [{"VulnerabilityID": "fixture-advisory"}]
    target.write_text(json.dumps(scan))
    assert gate.assess(tmp_path)["checks"]["trivy-frontend.json"] == "failed"


def test_public_gpg_triage_is_limited_to_exact_image_metadata(monkeypatch):
    triage = module("triage_secrets")
    value = f"GPG_KEY={triage.PYTHON_PUBLIC_GPG_FINGERPRINT}"
    content = json.dumps(
        {"Metadata": {"ImageConfig": {"config": {"Env": [value]}, "history": [{"created_by": f"ENV {value}"}]}}},
        indent=2,
    ).encode()
    monkeypatch.setattr(triage, "blob", lambda commit, path: content)
    finding = {"RuleID": "generic-api-key", "File": "reports/trivy-ml.json", "Commit": "a" * 40}
    lines = content.decode().splitlines()
    for index, line in enumerate(lines, 1):
        if value in line:
            assert triage.public_fingerprint_finding(finding | {"StartLine": index})
            assert not triage.public_fingerprint_finding(finding | {"File": ".env", "StartLine": index})
    monkeypatch.setattr(triage, "blob", lambda commit, path: content.replace(value.encode(), b"GPG_KEY=private-value"))
    assert not triage.public_fingerprint_finding(finding | {"StartLine": 1})


def test_provider_rotation_triage_is_attestation_and_fingerprint_specific():
    triage = module("triage_secrets")
    finding = {
        "Fingerprint": triage.ROTATED_PROVIDER_CREDENTIAL,
        "RuleID": "deployment-literal-secret",
        "File": "render.yaml",
        "Commit": "cc68c1159c1e37a6d579634d8a76dba6cfad98b8",
        "StartLine": 34,
    }
    assert triage.classify_finding(finding, False) == "untriaged_blocking"
    assert triage.classify_finding(finding | {"StartLine": 35}, True) == "untriaged_blocking"
    assert triage.classify_finding(finding, True) == "historical_provider_credential_rotated_operator_attested"


def test_untriaged_summary_contains_only_nonsecret_finding_metadata():
    triage = module("triage_secrets")
    finding = {
        "RuleID": "generic-api-key",
        "File": "fixture.env",
        "StartLine": 7,
        "Commit": "a" * 40,
        "Fingerprint": "fingerprint-only",
        "Secret": "do-not-print",
        "Match": "do-not-print",
    }
    result = triage.finding_metadata(finding, "untriaged_blocking")
    assert result == {
        "RuleID": "generic-api-key",
        "File": "fixture.env",
        "StartLine": 7,
        "Commit": "a" * 40,
        "Fingerprint": "fingerprint-only",
        "status": "untriaged_blocking",
    }
    assert "do-not-print" not in json.dumps(result)


def test_browser_receipt_checksum_triage_requires_actual_git_source(monkeypatch):
    triage = module("triage_secrets")
    monkeypatch.setattr(triage, "source_versions", lambda _commit, _path: [])
    source = b"verified fixture source\n"
    digest = hashlib.sha256(source).hexdigest()
    receipt = json.dumps({"source_sha256": {"frontend/src/fixture.js": digest}}, indent=2).encode()
    monkeypatch.setattr(triage, "blob", lambda _commit, path: receipt if path.endswith(".json") else source)
    line = next(i for i, value in enumerate(receipt.decode().splitlines(), 1) if digest in value)
    finding = {"RuleID": "generic-api-key", "File": "reports/frontend-oidc.json", "Commit": "a" * 40, "StartLine": line}
    assert triage.checksum_finding(finding)
    assert not triage.checksum_finding(finding | {"File": ".env"})
    monkeypatch.setattr(triage, "blob", lambda _commit, path: receipt if path.endswith(".json") else b"changed source")
    assert not triage.checksum_finding(finding)
    scalar = json.dumps({"source_sha256": digest}, indent=2).encode()
    monkeypatch.setattr(triage, "blob", lambda _commit, _path: scalar)
    assert not triage.checksum_finding(finding | {"StartLine": 2})


def test_checksum_paths_and_ancestor_proof_remain_cryptographically_bound(monkeypatch):
    triage = module("triage_secrets")
    source = b"historical source\n"
    digest = hashlib.sha256(source).hexdigest()
    for receipt_path, source_path in (
        ("reports/frontend-platform.json", "src/fixture.js"),
        ("reports/frontend-unit-tests.json", "frontend\\src\\fixture.js"),
        ("reports/runs/clean-fixture/frontend-platform.json", "src/fixture.js"),
        ("reports/runs/clean-fixture/platform-tests.json", "frontend/src/fixture.js"),
    ):
        receipt = json.dumps({"source_sha256": {source_path: digest}}, indent=2).encode()
        line = next(i for i, value in enumerate(receipt.decode().splitlines(), 1) if digest in value)

        def read(commit, path, receipt_path=receipt_path, receipt=receipt):
            if path == receipt_path:
                return receipt
            assert path == "frontend/src/fixture.js"
            return source if commit == "b" * 40 else b"current source\n"

        monkeypatch.setattr(triage, "blob", read)
        monkeypatch.setattr(triage, "source_versions", lambda _commit, _path: ["b" * 40])
        finding = {"RuleID": "generic-api-key", "File": receipt_path, "Commit": "a" * 40, "StartLine": line}
        assert triage.checksum_finding(finding)
        for invalid in (
            "/reports/platform-tests.json",
            "reports/runs/../platform-tests.json",
            "reports/runs/.hidden/platform-tests.json",
            "reports/runs/fixture/extra/platform-tests.json",
            "reports/archive/platform-tests.json",
        ):
            assert not triage.checksum_finding(finding | {"File": invalid})
        assert not triage.checksum_finding(finding | {"RuleID": "deployment-literal-secret"})
        monkeypatch.setattr(triage, "source_versions", lambda _commit, _path: [])
        assert not triage.checksum_finding(finding)


def test_reviewed_unreproducible_metadata_is_exact_fingerprint_only(monkeypatch):
    triage = module("triage_secrets")
    fingerprint = "024f3c893bf77154b2470ba5b989e72154a524a2:reports/platform-tests.json:generic-api-key:148"
    digest = "0" * 64
    content = ('{\n"source_sha256": {\n' + "\n" * 145 + '"contracts/ml-openapi.json": "' + digest + '"\n}}').encode()
    monkeypatch.setattr(triage, "blob", lambda _commit, _path: content)
    finding = {
        "Fingerprint": fingerprint,
        "Commit": fingerprint.split(":")[0],
        "File": "reports/platform-tests.json",
        "RuleID": "generic-api-key",
        "StartLine": 148,
    }
    assert triage.reviewed_stale_openapi_digest(finding)
    assert not triage.reviewed_stale_openapi_digest(finding | {"StartLine": 147})
    assert not triage.reviewed_stale_openapi_digest(finding | {"File": "new-secret.json"})


def test_live_manifest_checksum_requires_the_expected_field_and_actual_frontend_blob(monkeypatch):
    triage = module("triage_secrets")
    source = b"export const authentication = 'OIDC';\n"
    digest = hashlib.sha256(source).hexdigest()
    content = json.dumps({"console_source_sha256": {"src/platform/auth.mjs": digest}}, indent=2).encode()
    line = next(index for index, text in enumerate(content.decode().splitlines(), 1) if "auth.mjs" in text)
    paths = []

    def read(_commit, path):
        paths.append(path)
        return content if path.endswith(".json") else source

    monkeypatch.setattr(triage, "blob", read)
    monkeypatch.setattr(triage, "source_versions", lambda _commit, _path: [])
    finding = {
        "RuleID": "generic-api-key",
        "File": "reports/runs/local-upgrade/live-browser.json",
        "Commit": "a" * 40,
        "StartLine": line,
    }
    assert triage.checksum_finding(finding)
    assert "frontend/src/platform/auth.mjs" in paths
    assert not triage.checksum_finding(finding | {"File": "reports/runs/local-upgrade/other.json"})
    assert not triage.checksum_finding(finding | {"RuleID": "deployment-literal-secret"})
    monkeypatch.setattr(
        triage, "blob", lambda _commit, path: content if path.endswith(".json") else b"different source"
    )
    assert not triage.checksum_finding(finding)
    for key in ("console_source_sha256", "unrelated_metadata"):
        for path in ("../src/platform/auth.mjs", "/src/platform/auth.mjs", "frontend/src/platform/auth.mjs"):
            bad = json.dumps({key: {path: digest}}, indent=2).encode()
            monkeypatch.setattr(triage, "blob", lambda _commit, _path, value=bad: value)
            assert not triage.checksum_finding(finding | {"StartLine": 3})
