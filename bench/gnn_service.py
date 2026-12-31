"""Testcontainers-only factory. Not copied into the production image."""

import os
from pathlib import Path

from gnn_deadline import GnnDeadline
from mulenet_core.models import ModelBundle
from serving import create_app


def create_benchmark_app():
    if os.environ.get("MULENET_ALLOW_SYNTHETIC") != "true" or os.environ.get("MULENET_REGISTRY_DIR"):
        raise RuntimeError("Expected an isolated synthetic benchmark bundle")
    bundle = ModelBundle(Path(os.environ["MULENET_MODEL_DIR"]), allow_synthetic=True)
    if bundle.training["dataset"] != "sim" or bundle.training["data_provenance"] != "synthetic":
        raise RuntimeError("Only simulator artifacts may be used for the neural probe")
    # Exercise the unselected path without changing any artifact or registry entry.
    bundle.training = dict(bundle.training, selected_model="gnn")
    runner = GnnDeadline(bundle.directory / "gnn.ts", feature_count=len(bundle.names))
    try:
        if not runner.ready.wait(timeout=60):
            raise RuntimeError("GNN worker did not start")
        return create_app(bundle=bundle, gnn=runner)
    except Exception:
        runner.close()
        raise
