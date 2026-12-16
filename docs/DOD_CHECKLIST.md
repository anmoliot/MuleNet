# Definition of Done: Not Complete

Do not treat feature-foundation unit tests as production readiness. The work is
still implementing and verifying the remaining phases. Public benchmark inputs
have supplier metadata/hash receipts. Hosted [Verification](https://github.com/anmoliot/MuleNet/actions/runs/49236694616)
passes for checkpoint `d105252`, including the clean-checkout chain. Its separate
[Security run](https://github.com/anmoliot/MuleNet/actions/runs/49236694466) is not
green: the NVD secret is absent and the backend image build hit HTTP throttling.

- [x] Clean-checkout setup/data/train/eval/bench/test/lint: the fresh hosted Ubuntu checkout of commit d105252bdeced62aa8cb97a5e4ecae216bbccce1 passed the literal chain from an initially clean tree. It created fresh immutable candidates and a run-specific source/OS-lock-verified ML image, with no inherited model/image override. See [clean-checkout.json](../reports/clean-checkout.json), the [run-isolated reports](../reports/runs/ci-clean-49236694616/) and the [original hosted artifact with the full Make log](https://github.com/anmoliot/MuleNet/actions/runs/49236694616/artifacts/16727354233). The newer hosted artifact omits the separate raw timing ledger and is not promoted into the README latency table. Earlier complete raw timings remain [retained](../reports/runs/clean-ea158e5/). Simulator evaluation is explicitly opt-in and does not substitute for AMLworld.
- [x] Safe model loading and manifest/schema verification: enforced in the active service; legacy pickle sources/bundles retired. [Artifact tests](../reports/security-python-tests.json) and [unsafe-call gate](../reports/unsafe-paths.json) pass. Integrity hashes are not artifact publisher signatures.
- [ ] Complete leakage-audited benchmark results: full-network HI-Small and LI-Small USD temporal flow reports now score every edge/account without sampling; the fixed entity-disjoint split remains not estimable, so entity generalization is not established. PaySim and local-simulator results remain separate simulated benchmarks. See [generated full-network reports](../reports/metrics-amlworld-HI-Small-temporal.json) and [LI-Small report](../reports/metrics-amlworld-LI-Small-temporal.json).
- [ ] Real message-passing GNN, low-FPR ablation and latency evidence: GATv2/NeighborLoader, safe export, ablations and a measured model-only harness exist; full load/README gates remain.
- [x] Generated README metrics and local load percentiles: tables are rendered from JSON; [actual-network benchmark](../reports/latency-pipeline.json) measures individual ML HTTP and Kafka-producer-to-SSE requests under steady/burst load with bootstrap intervals. Local hot-account traffic is not deployment-scale capacity; the unselected neural path and separate component percentiles remain unmeasured.
- [x] Degradation, idempotency, DLQ and audit chain: the [current complete real-stack gate](../reports/platform-tests.json) passes after the public Spring/Kafka migration and explicit current-schema model selection. It includes healthy scoring, duplicate delivery, DLQ, injected ML outage, internal hold/review and audit integrity. Unit-only Java passes cannot satisfy this gate. This is local synthetic fixture evidence, not deployment-scale certification.
- [x] Authenticated investigator browser workflow: [demo receipt](../reports/frontend-platform.json) and [real Keycloak/Nginx receipt](../reports/frontend-oidc.json) pass complete analyst notes, supervisor release, audit and policy writes on both viewports, plus auditor read-only/reload. OIDC additionally rejects forged callback state and verifies provider logout; [Java acceptance](../reports/oidc-java-tests.json) rejects the application's password grant. No skips or flaky retries; source is verified against the checkout. Transactions and users are ephemeral fixtures. The [separate local Compose smoke](../reports/live-local-stack.json) verifies its declared same-timestamp fixture; cross-partition ordering and production identity deployment remain open.
- [ ] Authentication/secrets/supply-chain gates: negative security tests and complete current browser/stack acceptance pass. The hosted source/dependency/history checks and the current-source ML image verification/scan pass for `d105252`; the frontend image verification/scan passes in Verification. The Security workflow still fails closed: the Java advisory gate has no `NVD_API_KEY`, and Maven Central returned HTTP 429 before the backend image could build or scan. The incorrectly versioned Maven retry-property prefix is being corrected and must pass its own fresh hosted image build/scan. Existing-installation credential rotation is operator-attested, not independently verified. Older local receipt aggregation is not current-source or production approval.
- [ ] Required threat/model/runbook/privacy documentation: research-scope documents exist; current architecture measurements and audit closure remain incomplete.

Available evidence: [audit](AUDIT.md), [architecture](ARCHITECTURE.md),
[execution log](CHANGELOG_AGENT.md), [decisions](DECISIONS.md),
[generated foundation receipt](../reports/phase1-foundation.json).

Additional evidence: [frozen evaluation repeatability](../reports/evaluation-reproducibility.json),
[Linux retraining comparison](../reports/runs/linux-platform-eval-smoke-20261209.json)
and [Windows retraining comparison](../reports/runs/windows-platform-eval-smoke-20261209.json)
pass against independently repeated platform/runtime-bound references with strict
metric tolerances; legacy cross-platform differences remain disclosed and this
is not primary-benchmark effectiveness evidence.

Additional evaluation evidence:
[measured evaluations and primary limitations](../reports/metrics.json),
[isolated locked-runtime tests](../reports/platform-python-tests.json),
[strict serving/registry tests](../reports/serving-tests.json),
[platform contract and limitations](PLATFORM_CONTRACT.md).
