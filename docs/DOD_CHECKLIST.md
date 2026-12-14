# Definition of Done: Not Complete

Do not treat feature-foundation unit tests as production readiness. The work is
still implementing and verifying the remaining phases. Public benchmark inputs
have supplier metadata/hash receipts. Hosted Verification and Security are green
for checkpoint `ea158e5`; this current AMLworld change still needs its own hosted
workflow result.

- [x] Clean-checkout setup/data/train/eval/bench/test/lint: the fresh WSL2 clone of commit ea158e591d48469d1dad7379455585d50e535805 passed the literal chain from an initially clean tree. It created fresh immutable candidates and a run-specific source/OS-lock-verified ML image, with no inherited model/image override. See [clean-checkout.json](../reports/clean-checkout.json) and the [run-isolated reports, raw timings and test receipts](../reports/runs/clean-ea158e5/). Simulator evaluation is explicitly opt-in and does not substitute for AMLworld.
- [x] Safe model loading and manifest/schema verification: enforced in the active service; legacy pickle sources/bundles retired. [Artifact tests](../reports/security-python-tests.json) and [unsafe-call gate](../reports/unsafe-paths.json) pass. Integrity hashes are not artifact publisher signatures.
- [ ] Complete leakage-audited benchmark results: full-network HI-Small and LI-Small USD temporal flow reports now score every edge/account without sampling; the fixed entity-disjoint split remains not estimable, so entity generalization is not established. PaySim and local-simulator results remain separate simulated benchmarks. See [generated full-network reports](../reports/metrics-amlworld-HI-Small-temporal.json) and [LI-Small report](../reports/metrics-amlworld-LI-Small-temporal.json).
- [ ] Real message-passing GNN, low-FPR ablation and latency evidence: GATv2/NeighborLoader, safe export, ablations and a measured model-only harness exist; full load/README gates remain.
- [x] Generated README metrics and local load percentiles: tables are rendered from JSON; [actual-network benchmark](../reports/latency-pipeline.json) measures individual ML HTTP and Kafka-producer-to-SSE requests under steady/burst load with bootstrap intervals. Local hot-account traffic is not deployment-scale capacity; the unselected neural path and separate component percentiles remain unmeasured.
- [x] Degradation, idempotency, DLQ and audit chain: the [current complete real-stack gate](../reports/platform-tests.json) passes after the public Spring/Kafka migration and explicit current-schema model selection. It includes healthy scoring, duplicate delivery, DLQ, injected ML outage, internal hold/review and audit integrity. Unit-only Java passes cannot satisfy this gate. This is local synthetic fixture evidence, not deployment-scale certification.
- [x] Authenticated investigator browser workflow: [demo receipt](../reports/frontend-platform.json) and [real Keycloak/Nginx receipt](../reports/frontend-oidc.json) pass complete analyst notes, supervisor release, audit and policy writes on both viewports, plus auditor read-only/reload. OIDC additionally rejects forged callback state and verifies provider logout; [Java acceptance](../reports/oidc-java-tests.json) rejects the application's password grant. No skips or flaky retries; source is verified against the checkout. Transactions and users are ephemeral fixtures. The [separate local Compose smoke](../reports/live-local-stack.json) verifies its declared same-timestamp fixture; cross-partition ordering and production identity deployment remain open.
- [ ] Authentication/secrets/supply-chain gates: negative security tests and complete current browser/stack acceptance pass. Hosted [Verification](https://github.com/anmoliot/MuleNet/actions/runs/49215267662) and [Security](https://github.com/anmoliot/MuleNet/actions/runs/49215267894) pass for checkpoint `ea158e5`. The current local receipt aggregation has nine checks passing; `trivy-ml` is stale because this source adds an evaluation module that is copied into the ML image. This environment lacks an accessible Docker CLI and WSL launch is denied, so only a fresh hosted build/scan can attest the updated image. Existing-installation credential rotation is operator-attested, not independently verified. Local receipt aggregation is not production approval.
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
