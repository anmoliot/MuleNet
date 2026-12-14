"""Verify the actual minimal ML container and optionally record its signed OS inventory."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBE = r"""
import errno,hashlib,importlib.util,json,os,platform,shutil,ssl,sqlite3,sys
from pathlib import Path
import numpy,scipy,torch,torch_geometric,xgboost,skops,fastapi,redis,httpx,uvicorn,serving
assert os.getuid() == os.getgid() == 10001
assert all(shutil.which(name) is None for name in ("sh","bash","apk","apt","pip","uv","curl","wget","git"))
assert importlib.util.find_spec("pip") is None
target = Path("/app/.read-only-probe")
try:
    target.write_text("unexpected writable application directory")
except OSError as error:
    assert error.errno == errno.EROFS
else:
    target.unlink()
    raise AssertionError("Application root is writable")
copied = {}
for name in json.loads(sys.argv[1]):
    relative = name.removeprefix("ml_service/")
    copied[name] = hashlib.sha256((Path("/app") / relative).read_bytes()).hexdigest()
print(json.dumps({
    "uid":os.getuid(),"gid":os.getgid(),"read_only_verified":True,
    "tools_absent":True,"imports_verified":True,"python":platform.python_version(),
    "architecture":platform.machine(),"openssl":ssl.OPENSSL_VERSION,"sqlite":sqlite3.sqlite_version,
    "os_release":Path("/etc/os-release").read_text(),
    "apk_inventory":Path("/lib/apk/db/installed").read_text(),"copied_source_sha256":copied,
},sort_keys=True))
"""


def inventory(text):
    packages = {}
    for block in text.strip().split("\n\n"):
        fields = dict(line.split(":", 1) for line in block.splitlines() if line.startswith(("P:", "V:")))
        name, version = fields.get("P", ""), fields.get("V", "")
        if (
            not re.fullmatch(r"[a-z0-9][a-z0-9+_.-]*", name)
            or not re.fullmatch(r"[A-Za-z0-9+_.:~\-]+", version)
            or name in packages
        ):
            raise ValueError("Missing, duplicate or unsafe APK inventory entry")
        packages[name] = version
    return dict(sorted(packages.items()))


def lock_bytes(packages):
    return ("\n".join(f"{name}={version}" for name, version in sorted(packages.items())) + "\n").encode()


def sources(root=ROOT):
    paths = list((root / "ml_service").rglob("*.py"))
    paths += [root / "ml_service" / name for name in ("Dockerfile", "runtime-packages.lock")]
    paths += [root / name for name in ("pyproject.toml", "uv.lock")]
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(paths)}


def validate(payload, before, package_lock):
    if not all(payload[name] is True for name in ("read_only_verified", "tools_absent", "imports_verified")):
        raise ValueError("Runtime restrictions/import checks failed")
    if payload["uid"] != 10001 or payload["gid"] != 10001 or "ID=wolfi" not in payload["os_release"].splitlines():
        raise ValueError("Unexpected runtime identity or OS")
    if payload["copied_source_sha256"] != before:
        raise ValueError("Image source differs from the current checkout")
    if lock_bytes(inventory(payload["apk_inventory"])) != package_lock:
        raise ValueError("Installed OS packages differ from the reviewed lock")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wsl", action="store_true")
    parser.add_argument("--image", default="mulenet/ml:local")
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--write-runtime-lock", action="store_true", help="Collect OS pins; does not pass image acceptance"
    )
    parser.add_argument("--replace-reviewed-lock", action="store_true")
    args = parser.parse_args()
    if args.replace_reviewed_lock and not args.write_runtime_lock:
        parser.error("Lock replacement requires explicit --write-runtime-lock")
    if args.write_runtime_lock and args.out is None:
        parser.error("Collection needs a separate explicit --out; it is not an accepted smoke report")
    prefix = ["wsl", "--user", "root", "--exec", "docker"] if args.wsl else ["docker"]

    def docker(*command):
        result = subprocess.run([*prefix, *command], capture_output=True, text=True, check=False, timeout=300)
        if result.returncode:
            raise RuntimeError(f"Docker check failed: {result.stderr[-2000:]}")
        return result.stdout

    before = {} if args.write_runtime_lock else sources()
    image = json.loads(docker("image", "inspect", args.image))[0]
    if image["Config"]["User"] != "10001:10001":
        raise ValueError("Image must declare the unprivileged runtime user/group")
    container = None
    try:
        container = docker(
            "create",
            "--read-only",
            "--network",
            "none",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=128m",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "--entrypoint",
            "/app/.venv/bin/python",
            args.image,
            "-c",
            PROBE,
            json.dumps(sorted(before)),
        ).strip()
        config = json.loads(docker("container", "inspect", container))[0]["HostConfig"]
        if not (
            config["ReadonlyRootfs"]
            and config["NetworkMode"] == "none"
            and config["CapDrop"] == ["ALL"]
            and "no-new-privileges:true" in config["SecurityOpt"]
        ):
            raise ValueError("Docker did not apply the requested runtime restrictions")
        payload = json.loads(docker("start", "--attach", container))
        packages = inventory(payload["apk_inventory"])
        lock = ROOT / "ml_service/runtime-packages.lock"
        if args.write_runtime_lock:
            if lock.exists() and not args.replace_reviewed_lock:
                raise FileExistsError("Reviewed OS lock exists; explicit replacement required")
            lock.write_bytes(lock_bytes(packages))
        else:
            validate(payload, before, lock.read_bytes())
            if before != sources():
                raise ValueError("Source changed during the image verification")
        payload.pop("apk_inventory")
        report = dict(
            payload,
            packages=packages,
            pass_=not args.write_runtime_lock,
            image_id=image["Id"],
            image=args.image,
            source_sha256=before,
            source_unchanged_during_run=not args.write_runtime_lock,
            network="none",
            capabilities_dropped="ALL",
            no_new_privileges=True,
            lock_sha256=hashlib.sha256(lock.read_bytes()).hexdigest(),
            scope="Actual minimal container/import/source smoke; no model effectiveness, HTTP authorization or production certification",
        )
        report["pass"] = report.pop("pass_")
        output = args.out or ROOT / "reports/ml-image.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({name: report[name] for name in ("pass", "image_id", "image", "network", "lock_sha256")}))
    finally:
        if container:
            docker("rm", "--force", container)


if __name__ == "__main__":
    main()
