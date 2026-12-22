"""Scan an identity-verified image archive without exposing the Docker daemon."""

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
SCANNER = "aquasec/trivy:0.76.2@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb"
INPUT = "/input/image.tar"
DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
MAX_ARCHIVE_MEMBERS = 10000
MAX_LAYER_BYTES = 4 * 1024**3
MAX_IMAGE_BYTES = 8 * 1024**3


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_archive(path, inspected):
    """Verify Docker or OCI digest links without extracting any archive member."""
    with tarfile.open(path, "r:*") as archive:
        entries, names = [], set()
        for entry in archive:
            if len(entries) >= MAX_ARCHIVE_MEMBERS or entry.name in names:
                raise ValueError("Ambiguous or oversized archive member list")
            entries.append(entry)
            names.add(entry.name)
        for entry in entries:
            member_path = PurePosixPath(entry.name)
            if (
                member_path.is_absolute()
                or "\\" in entry.name
                or ":" in entry.name
                or any(part in ("", ".", "..") for part in member_path.parts)
                or not (entry.isfile() or entry.isdir())
            ):
                raise ValueError("Unsafe outer archive member")

        names_by_entry = {entry.name: entry for entry in entries}

        def member(name):
            if not re.fullmatch(r"[a-zA-Z0-9_./-]+", name) or name.startswith("/") or ".." in name.split("/"):
                raise ValueError("Unsafe archive member name")
            entry = names_by_entry.get(name)
            if entry is None:
                raise ValueError("Missing image archive member")
            if not entry.isfile():
                raise ValueError("Archive content must be a regular file, not a link")
            return entry

        def read_json(name):
            entry = member(name)
            if entry.size > 4 * 1024 * 1024:
                raise ValueError("Oversized image metadata")
            with archive.extractfile(entry) as stream:
                data = stream.read()
            return data, json.loads(data)

        def digest_member(name):
            with archive.extractfile(member(name)) as stream:
                return "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()

        def diff_id(name):
            with archive.extractfile(member(name)) as stream:
                magic = stream.read(4)
                stream.seek(0)
                if magic.startswith(b"\x1f\x8b"):
                    stream = gzip.GzipFile(fileobj=stream)
                elif magic.startswith(b"\x28\xb5\x2f\xfd"):
                    raise ValueError("Zstandard image layers require an explicitly reviewed decoder")
                digest, size = hashlib.sha256(), 0
                while chunk := stream.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_LAYER_BYTES:
                        raise ValueError("Uncompressed layer exceeds the verification size limit")
                    digest.update(chunk)
                return "sha256:" + digest.hexdigest(), size

        def blob_name(digest):
            if not DIGEST.fullmatch(digest):
                raise ValueError("Only SHA-256 image descriptors are supported")
            return "blobs/sha256/" + digest.removeprefix("sha256:")

        def descriptor_json(descriptor):
            name = blob_name(descriptor["digest"])
            data, parsed = read_json(name)
            if len(data) != descriptor["size"] or "sha256:" + hashlib.sha256(data).hexdigest() != descriptor["digest"]:
                raise ValueError("Image descriptor digest/size mismatch")
            return parsed

        _, manifests = read_json("manifest.json")
        if len(manifests) != 1:
            raise ValueError("Expected one exported platform image")
        manifest = manifests[0]
        config_bytes, config = read_json(manifest["Config"])
        config_id = "sha256:" + hashlib.sha256(config_bytes).hexdigest()
        if manifest["Config"] not in (blob_name(config_id), config_id[7:] + ".json"):
            raise ValueError("Image config filename does not match its content")
        if config["rootfs"]["diff_ids"] != inspected["RootFS"]["Layers"]:
            raise ValueError("Archive root filesystem differs from the inspected image")
        if config["architecture"] != inspected["Architecture"] or config["os"] != inspected["Os"]:
            raise ValueError("Archive platform differs from the inspected image")
        image_id = inspected["Id"]
        layers = manifest["Layers"]
        if not layers or len(layers) != len(config["rootfs"]["diff_ids"]):
            raise ValueError("Missing or inconsistent image layers")
        uncompressed_size = 0
        for name, expected in zip(layers, config["rootfs"]["diff_ids"], strict=True):
            actual, layer_size = diff_id(name)
            uncompressed_size += layer_size
            if uncompressed_size > MAX_IMAGE_BYTES:
                raise ValueError("Uncompressed image exceeds the verification size limit")
            if actual != expected:
                raise ValueError("Exported layer does not match the immutable image diff ID")
        if image_id != config_id:
            # The containerd image store reports a manifest/index ID, not a config ID.
            _, index = read_json("index.json")
            roots = [entry for entry in index["manifests"] if entry["digest"] == image_id]
            if len(roots) != 1:
                raise ValueError("Archive is not rooted at the inspected immutable image ID")
            current = descriptor_json(roots[0])
            if "manifests" in current:
                matching = [
                    entry
                    for entry in current["manifests"]
                    if entry.get("platform", {}).get("os") == inspected["Os"]
                    and entry.get("platform", {}).get("architecture") == inspected["Architecture"]
                    and entry.get("annotations", {}).get("vnd.docker.reference.type") != "attestation-manifest"
                ]
                if len(matching) != 1:
                    raise ValueError("No unambiguous runtime platform in the image index")
                current = descriptor_json(matching[0])
            if current["config"]["digest"] != config_id or descriptor_json(current["config"]) != config:
                raise ValueError("OCI manifest/config mismatch")
            if [blob_name(layer["digest"]) for layer in current["layers"]] != layers:
                raise ValueError("Docker and OCI layer lists differ")
            for layer in current["layers"]:
                name = blob_name(layer["digest"])
                if member(name).size != layer["size"] or digest_member(name) != layer["digest"]:
                    raise ValueError("OCI layer digest/size mismatch")
        return {"image_id": image_id, "config_id": config_id, "archive_sha256": sha256(path)}


def scanner_command(archive, cache, output, uid, gid, *, sbom=False):
    if uid <= 0 or gid <= 0:
        raise ValueError("Scanner must run with an unprivileged UID and GID")
    mounts = [
        f"type=bind,source={archive},target={INPUT},readonly",
        f"type=bind,source={cache},target=/cache",
        f"type=bind,source={output},target=/output",
    ]
    command = [
        "docker",
        "run",
        "--rm",
        "--read-only",
        "--user",
        f"{uid}:{gid}",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,mode=1777",
    ]
    for mount in mounts:
        command += ["--mount", mount]
    command += [
        SCANNER,
        "image",
        "--quiet",
        "--cache-dir",
        "/cache",
        "--timeout",
        "30m",
        "--scanners",
        "vuln",
        "--input",
        INPUT,
        "--format",
        "cyclonedx" if sbom else "json",
        "--output",
        "/output/sbom.json" if sbom else "/output/scan.json",
    ]
    if not sbom:
        command += ["--exit-code", "1"]
    return command


def validate_scan(scan, identity):
    if scan.get("ArtifactType") != "container_image" or scan.get("ArtifactName") != INPUT:
        raise ValueError("Scan is not from the supplied image archive")
    metadata = scan.get("Metadata", {})
    if metadata.get("ImageID") != identity["config_id"]:
        raise ValueError("Scanner image config digest differs from the verified archive")
    results = scan.get("Results")
    if not results or not any(result.get("Class") == "os-pkgs" for result in results):
        raise ValueError("Missing operating-system scan coverage")
    return not any(result.get("Vulnerabilities") for result in results)


def scan_target(service, tag, directory):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,127}", tag):
        raise ValueError("Expected a bounded local Docker tag")
    if tag != "local" and (ROOT / "reports/runs").resolve() not in directory.resolve().parents:
        raise ValueError("Candidate image receipts must use an isolated directory under reports/runs")
    return f"mulenet/{service}:{tag}"


def execute(service, directory, cache_directory=None, *, tag="local"):
    if os.name != "posix":
        raise ValueError("Run this scanner on Linux (including WSL) with a native Linux temporary directory")
    image = scan_target(service, tag, directory)
    report = {"image": image, "scanner": SCANNER, "mode": "read_only_archive", "passed": False}
    directory.mkdir(parents=True, exist_ok=True)
    receipt = directory / f"image-scan-{service}.json"
    uid, gid = (65532, 65532) if os.getuid() == 0 else (os.getuid(), os.getgid())
    report["scanner_uid"] = uid
    report["docker_socket_mounted"] = False
    report["source_sha256"] = {"scripts/scan_image_archive.py": sha256(Path(__file__))}

    def docker_inspect():
        return json.loads(subprocess.check_output(["docker", "image", "inspect", image], text=True, timeout=60))[0]

    try:
        before = docker_inspect()
        with tempfile.TemporaryDirectory(prefix="mulenet-image-scan-") as temporary:
            root = Path(temporary)
            archive, output = root / "image.tar", root / "output"
            cache = cache_directory.resolve() if cache_directory else root / "cache"
            for path in (output, cache):
                path.mkdir(mode=0o700, parents=True, exist_ok=True)
                if path.is_symlink():
                    raise ValueError("Scanner writable directories must not be symlinks")
                if os.getuid() == 0:
                    os.chown(path, uid, gid)
            subprocess.run(["docker", "image", "save", "--output", str(archive), image], check=True, timeout=600)
            archive.chmod(0o444)
            identity = inspect_archive(archive, before)
            report.update(identity)
            results = []
            for sbom, filename in ((False, f"trivy-{service}.json"), (True, f"sbom-{service}-image.json")):
                command = scanner_command(archive, cache, output, uid, gid, sbom=sbom)
                result = subprocess.run(command, check=False, timeout=1900)
                results.append(result.returncode)
                generated = output / ("sbom.json" if sbom else "scan.json")
                if generated.is_file():
                    shutil.copyfile(generated, directory / filename)
                if result.returncode not in ({0} if sbom else {0, 1}) or not generated.is_file():
                    raise RuntimeError(f"Scanner failed to produce {filename}, exit {result.returncode}")
            scan_path = directory / f"trivy-{service}.json"
            scan = json.loads(scan_path.read_bytes())
            sbom_path = directory / f"sbom-{service}-image.json"
            sbom = json.loads(sbom_path.read_bytes())
            if sbom.get("bomFormat") != "CycloneDX" or not sbom.get("components"):
                raise ValueError("Missing CycloneDX package inventory")
            unchanged = sha256(archive) == identity["archive_sha256"] and docker_inspect()["Id"] == before["Id"]
            report.update(
                scan_sha256=sha256(scan_path),
                sbom_sha256=sha256(sbom_path),
                scanner_exit_codes=results,
                image_unchanged_during_scan=unchanged,
                passed=validate_scan(scan, identity) and unchanged and results == [0, 0],
            )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        tarfile.TarError,
        subprocess.SubprocessError,
        RuntimeError,
    ) as exc:
        report["error"] = str(exc)
    receipt.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", choices=["ml", "backend", "frontend"], required=True)
    parser.add_argument("--tag", default="local", help="Alternate build tag for isolated candidate scans")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "reports")
    parser.add_argument("--cache-dir", type=Path, help="Dedicated native-Linux scanner cache; never a Docker socket")
    args = parser.parse_args()
    report = execute(args.service, args.out_dir.resolve(), args.cache_dir, tag=args.tag)
    print(json.dumps(report, sort_keys=True))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
