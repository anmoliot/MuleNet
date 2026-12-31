from concurrent.futures import ThreadPoolExecutor

import torch
from gnn_deadline import GnnDeadline


class TinyGnn(torch.nn.Module):
    def forward(self, x, edge_index, edge_attr):
        return x[:, 0] + torch.zeros(x.shape[0], dtype=x.dtype)


def test_worker_serializes_concurrent_requests_inside_deadlines(tmp_path):
    model_path = tmp_path / "gnn.ts"
    features = torch.arange(8, dtype=torch.float32).reshape(8, 1)
    edges = torch.tensor([[0, 1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 6]], dtype=torch.long)
    attributes = torch.zeros(6, 3)
    torch.jit.save(torch.jit.trace(TinyGnn(), (features, edges, attributes)), model_path)
    graph = type("Graph", (), {"x": features, "edge_index": edges, "edge_attr": attributes})()
    runner = GnnDeadline(model_path, timeout_seconds=2.0)
    try:
        assert runner.ready.wait(timeout=30), "Actual GNN worker failed to load"
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: runner.predict(graph), range(8)))
        assert len(results) == 8
        assert all(torch.isfinite(torch.from_numpy(values)).all() for values in results)
    finally:
        runner.close()
