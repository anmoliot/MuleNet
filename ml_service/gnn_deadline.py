"""Single bounded GNN process; a deadline kills computation, not just its waiter."""

import multiprocessing as mp
import queue
import threading
import time
from pathlib import Path


def _worker(model_path, incoming, outgoing, ready, feature_count):
    import torch

    torch.set_num_threads(1)
    model = torch.jit.load(model_path, map_location="cpu").eval()
    if feature_count is not None:
        # TorchScript specializes on early forwards. Do this before admitting requests.
        with torch.no_grad():
            x = torch.zeros(2, feature_count)
            edges = torch.tensor([[0], [1]], dtype=torch.long)
            attributes = torch.zeros(1, 3)
            for _ in range(3):
                logits = model(x, edges, attributes)
                if logits.numel() != len(x) or not torch.isfinite(logits).all():
                    raise RuntimeError("GNN startup self-test failed")
    ready.set()
    while True:
        values = incoming.get()
        if values is None:
            return
        try:
            x, edges, attributes = [torch.from_numpy(value) for value in values]
            with torch.no_grad():
                outgoing.put((True, torch.sigmoid(model(x, edges, attributes)).numpy()))
        except Exception:
            outgoing.put((False, "GNN inference failed"))


class GnnDeadline:
    def __init__(self, model_path: Path, timeout_seconds=0.2, cooldown_seconds=30, *, feature_count=None):
        self.context = mp.get_context("spawn")
        self.path = str(model_path)
        self.timeout = timeout_seconds
        self.cooldown = cooldown_seconds
        self.feature_count = feature_count
        self.lock = threading.Lock()
        self.failures = 0
        self.open_until = 0.0
        self.process = None
        self._start()

    def _start(self):
        self.incoming = self.context.Queue(maxsize=1)
        self.outgoing = self.context.Queue(maxsize=1)
        self.ready = self.context.Event()
        self.process = self.context.Process(
            target=_worker, args=(self.path, self.incoming, self.outgoing, self.ready, self.feature_count), daemon=True
        )
        self.process.start()

    def predict(self, graph):
        deadline = time.monotonic() + self.timeout
        if time.monotonic() < self.open_until:
            raise TimeoutError("GNN circuit open")
        if not self.lock.acquire(timeout=max(0.0, deadline - time.monotonic())):
            raise TimeoutError("GNN queue deadline exceeded")
        try:
            if time.monotonic() < self.open_until:
                raise TimeoutError("GNN circuit open")
            if self.process is None or not self.process.is_alive():
                self._start()
            if not self.ready.is_set():
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not self.ready.wait(timeout=remaining):
                    raise TimeoutError("GNN warming")
            remaining = deadline - time.monotonic()
            try:
                self.incoming.put(
                    (graph.x.numpy(), graph.edge_index.numpy(), graph.edge_attr.numpy()),
                    timeout=max(0.0, remaining),
                )
            except queue.Full:
                self.close()
                self.failures += 1
                self.open_until = time.monotonic() + self.cooldown
                raise TimeoutError("GNN input queue deadline exceeded") from None
            try:
                ok, values = self.outgoing.get(timeout=max(0.0, deadline - time.monotonic()))
            except queue.Empty:
                self.close()
                self.failures += 1
                self.open_until = time.monotonic() + self.cooldown
                raise TimeoutError("GNN hard deadline exceeded; process terminated") from None
            if not ok:
                self.failures += 1
                if self.failures >= 3:
                    self.open_until = time.monotonic() + self.cooldown
                raise RuntimeError(values)
            self.failures = 0
            return values
        finally:
            self.lock.release()

    def close(self):
        if self.process:
            self.process.terminate()
            self.process.join(timeout=0.2)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(timeout=0.2)
            self.process = None
            # A killed reader can leave the multiprocessing feeder blocked on a pipe.
            for channel in (self.incoming, self.outgoing):
                channel.cancel_join_thread()
                channel.close()
