import copy
import gzip
import hashlib
import io
import json
import tarfile

import pytest
from test_platform_tools import module


def archive_fixture(path, *, oci=False, compressed=False, mutate=None):
    entries = {}

    def blob(content):
        raw = content if isinstance(content, bytes) else json.dumps(content).encode()
        digest = "sha256:" + hashlib.sha256(raw).hexdigest()
        name = "blobs/sha256/" + digest[7:]
        entries[name] = raw
        return {"digest": digest, "size": len(raw)}

    layer_data = b"fixture image layer, not an executable"
    layer = blob(gzip.compress(layer_data, mtime=0) if compressed else layer_data)
    diff_id = "sha256:" + hashlib.sha256(layer_data).hexdigest()
    config = blob({"architecture": "amd64", "os": "linux", "rootfs": {"diff_ids": [diff_id]}})
    manifest = {
        "Config": "blobs/sha256/" + config["digest"][7:],
        "Layers": ["blobs/sha256/" + layer["digest"][7:]],
        "RepoTags": ["mulenet/ml:local"],
    }
    image_id = config["digest"]
    if oci:
        runtime = blob({"config": config, "layers": [layer]})
        runtime["platform"] = {"architecture": "amd64", "os": "linux"}
        index = blob({"manifests": [runtime]})
        entries["index.json"] = json.dumps({"manifests": [index]}).encode()
        image_id = index["digest"]
    entries["manifest.json"] = json.dumps([manifest]).encode()
    inspected = {"Id": image_id, "RootFS": {"Layers": [diff_id]}, "Architecture": "amd64", "Os": "linux"}
    if mutate:
        mutate(entries, manifest, inspected)
    with tarfile.open(path, "w") as archive:
        for name, data in entries.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
    return inspected, config["digest"]


@pytest.mark.parametrize("oci", [False, True])
@pytest.mark.parametrize("compressed", [False, True])
def test_archive_verifies_image_identity_and_layer_bytes(tmp_path, oci, compressed):
    scanner = module("scan_image_archive")
    path = tmp_path / "image.tar"
    inspected, config_id = archive_fixture(path, oci=oci, compressed=compressed)
    proof = scanner.inspect_archive(path, inspected)
    assert proof["config_id"] == config_id
    assert proof["image_id"] == inspected["Id"]
    assert proof["archive_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    for key, value in (("Id", "sha256:" + "0" * 64), ("Architecture", "arm64"), ("RootFS", {"Layers": []})):
        with pytest.raises((ValueError, KeyError)):
            scanner.inspect_archive(path, dict(inspected, **{key: value}))


@pytest.mark.parametrize("oci", [False, True])
@pytest.mark.parametrize("compressed", [False, True])
def test_archive_rejects_tampered_layer_and_config(tmp_path, oci, compressed):
    scanner = module("scan_image_archive")
    for target in ("Config", "Layers"):

        def corrupt(entries, manifest, inspected, target=target):
            name = manifest[target][0] if target == "Layers" else manifest[target]
            entries[name] += b" "

        path = tmp_path / f"tampered-{target}.tar"
        inspected, _ = archive_fixture(path, oci=oci, compressed=compressed, mutate=corrupt)
        with pytest.raises((ValueError, OSError), match="digest|content|diff ID|gzip"):
            scanner.inspect_archive(path, inspected)


def test_archive_rejects_links_and_ambiguous_members(tmp_path):
    scanner = module("scan_image_archive")
    path = tmp_path / "image.tar"
    inspected, _ = archive_fixture(path)
    with tarfile.open(path, "a") as archive:
        entry = tarfile.TarInfo("manifest.json")
        archive.addfile(entry, io.BytesIO())
    with pytest.raises(ValueError, match="Ambiguous"):
        scanner.inspect_archive(path, inspected)
    with tarfile.open(path, "w") as archive:
        entry = tarfile.TarInfo("manifest.json")
        entry.type = tarfile.SYMTYPE
        entry.linkname = "/etc/passwd"
        archive.addfile(entry)
    with pytest.raises(ValueError, match="Unsafe outer"):
        scanner.inspect_archive(path, inspected)


def test_archive_rejects_outer_path_traversal(tmp_path):
    scanner = module("scan_image_archive")
    path = tmp_path / "image.tar"
    inspected, _ = archive_fixture(path)
    with tarfile.open(path, "a") as archive:
        entry = tarfile.TarInfo("../outside")
        entry.size = 1
        archive.addfile(entry, io.BytesIO(b"x"))
    with pytest.raises(ValueError, match="Unsafe outer"):
        scanner.inspect_archive(path, inspected)


def test_scanner_cannot_access_daemon_or_workspace_and_does_not_filter_findings(tmp_path):
    scanner = module("scan_image_archive")
    for sbom in (False, True):
        command = scanner.scanner_command(
            tmp_path / "image.tar", tmp_path / "cache", tmp_path / "out", 65532, 65532, sbom=sbom
        )
        assert command[:6] == ["docker", "run", "--rm", "--read-only", "--user", "65532:65532"]
        assert command.count("--mount") == 3
        assert scanner.SCANNER in command
        assert f"type=bind,source={tmp_path / 'image.tar'},target=/input/image.tar,readonly" in command
        assert "--privileged" not in command and "--network" not in command
        assert not any("docker.sock" in arg or "DOCKER_HOST" in arg for arg in command)
        assert "--cap-drop" in command and "no-new-privileges:true" in command
        assert "--ignore-unfixed" not in command and "--severity" not in command
        assert "--skip-db-update" not in command and "--ignorefile" not in command
        assert command[command.index("--input") + 1] == "/input/image.tar"
    with pytest.raises(ValueError, match="unprivileged"):
        scanner.scanner_command("a", "b", "c", 0, 0)


def test_candidate_scans_require_isolated_output_and_cannot_change_repository(tmp_path, monkeypatch):
    scanner = module("scan_image_archive")
    monkeypatch.setattr(scanner, "ROOT", tmp_path)
    reports = tmp_path / "reports"
    candidate = reports / "runs/patch"
    assert scanner.scan_target("backend", "local", reports) == "mulenet/backend:local"
    assert scanner.scan_target("ml", "patched-1", candidate) == "mulenet/ml:patched-1"
    for tag in ("", "-x", "registry/image", "x:y", "x" * 129):
        with pytest.raises(ValueError, match="tag"):
            scanner.scan_target("ml", tag, candidate)
    for path in (reports, reports / "runs", candidate / "../.."):
        with pytest.raises(ValueError, match="isolated"):
            scanner.scan_target("ml", "patched-1", path)


def test_scan_validator_rejects_missing_coverage_wrong_image_and_findings():
    scanner = module("scan_image_archive")
    report = {
        "ArtifactType": "container_image",
        "ArtifactName": "/input/image.tar",
        "Metadata": {"ImageID": "sha256:" + "1" * 64},
        "Results": [{"Class": "os-pkgs"}],
    }
    identity = {"config_id": report["Metadata"]["ImageID"]}
    assert scanner.validate_scan(report, identity)
    for key, value in (("ArtifactName", "mulenet/ml:local"), ("Metadata", {}), ("Results", [])):
        with pytest.raises(ValueError):
            scanner.validate_scan(dict(report, **{key: value}), identity)
    vulnerable = copy.deepcopy(report)
    vulnerable["Results"][0]["Vulnerabilities"] = [{"VulnerabilityID": "test-finding"}]
    assert not scanner.validate_scan(vulnerable, identity)


def test_gate_binds_archive_scan_and_sbom_to_current_source_and_smoke(tmp_path, monkeypatch):
    gate = module("security_gate")
    scanner = module("scan_image_archive")
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    source = tmp_path / "scripts/scan_image_archive.py"
    source.parent.mkdir()
    source.write_text("fixture scanner source")
    scan = {
        "ArtifactName": "/input/image.tar",
        "ArtifactType": "container_image",
        "Metadata": {"ImageID": "config"},
        "Results": [{"Class": "os-pkgs"}],
    }
    scan_path = tmp_path / "trivy-frontend.json"
    scan_path.write_text(json.dumps(scan))
    sbom_path = tmp_path / "sbom-frontend-image.json"
    sbom_path.write_text(json.dumps({"bomFormat": "CycloneDX", "components": [{"name": "fixture"}]}))
    (tmp_path / "frontend-image.json").write_text(json.dumps({"pass": True, "image_id": "index"}))
    receipt = {
        "passed": True,
        "image": "mulenet/frontend:local",
        "image_id": "index",
        "config_id": "config",
        "mode": "read_only_archive",
        "scanner": scanner.SCANNER,
        "docker_socket_mounted": False,
        "scanner_uid": 65532,
        "image_unchanged_during_scan": True,
        "scanner_exit_codes": [0, 0],
        "scan_sha256": hashlib.sha256(scan_path.read_bytes()).hexdigest(),
        "sbom_sha256": hashlib.sha256(sbom_path.read_bytes()).hexdigest(),
        "source_sha256": {"scripts/scan_image_archive.py": hashlib.sha256(source.read_bytes()).hexdigest()},
    }
    target = tmp_path / "image-scan-frontend.json"
    target.write_text(json.dumps(receipt))
    assert gate.assess(tmp_path)["checks"]["trivy-frontend.json"] == "passed"
    for key, value in (
        ("passed", False),
        ("scanner", "aquasec/trivy:latest"),
        ("image_id", "different"),
        ("config_id", "different"),
        ("image", "mulenet/frontend:patched-1"),
        ("docker_socket_mounted", True),
        ("scanner_uid", 0),
        ("scanner_exit_codes", [1, 0]),
        ("scan_sha256", "changed"),
        ("sbom_sha256", "changed"),
        ("source_sha256", {}),
        ("image_unchanged_during_scan", False),
    ):
        target.write_text(json.dumps(dict(receipt, **{key: value})))
        assert gate.assess(tmp_path)["checks"]["trivy-frontend.json"] == "failed"
    scan["ArtifactName"] = "mulenet/frontend:local"
    scan["Metadata"]["ImageID"] = "index"
    scan_path.write_text(json.dumps(scan))
    target.write_text(json.dumps({"passed": False, "error": "scanner did not start"}))
    assert gate.assess(tmp_path)["checks"]["trivy-frontend.json"] != "passed"
