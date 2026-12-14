import copy

import pytest
from test_platform_tools import module


def test_os_inventory_is_complete_deterministic_and_rejects_unsafe_pins():
    image = module("verify_ml_image")
    packages = image.inventory("P:zlib\nV:1.4-r0\n\nP:python-3.13\nV:3.13.18_git20261130-r0\n")
    assert image.lock_bytes(packages) == b"python-3.13=3.13.18_git20261130-r0\nzlib=1.4-r0\n"
    for text in ("", "P:missing-version", "P:--unsafe\nV:1", "P:pkg\nV:1;bad", "P:pkg\nV:1\n\nP:pkg\nV:2"):
        with pytest.raises(ValueError, match="inventory"):
            image.inventory(text)


def test_ml_image_acceptance_binds_os_source_identity_and_runtime_restrictions():
    image = module("verify_ml_image")
    sources = {"ml_service/serving.py": "digest"}
    payload = {
        "uid": 10001,
        "gid": 10001,
        "os_release": "ID=wolfi\n",
        "copied_source_sha256": sources,
        "apk_inventory": "P:python-3.13\nV:3.13.18-r0\n",
        "read_only_verified": True,
        "tools_absent": True,
        "imports_verified": True,
    }
    lock = b"python-3.13=3.13.18-r0\n"
    image.validate(payload, sources, lock)
    for key, value in (
        ("uid", 0),
        ("gid", 0),
        ("os_release", "ID=alpine\n"),
        ("read_only_verified", False),
        ("tools_absent", False),
        ("imports_verified", False),
        ("copied_source_sha256", {"ml_service/serving.py": "changed"}),
        ("apk_inventory", "P:python-3.13\nV:0-r0\n"),
    ):
        changed = copy.deepcopy(payload)
        changed[key] = value
        with pytest.raises(ValueError):
            image.validate(changed, sources, lock)
