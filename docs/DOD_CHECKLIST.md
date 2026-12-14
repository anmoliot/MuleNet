# Definition of Done: Not Complete

Do not treat feature-foundation unit tests as production readiness. The work is
still implementing and verifying the remaining phases. Public benchmark inputs
have now been downloaded with supplier metadata/hash receipts; credentials are
no longer an acquisition blocker. The operator merged the published phase
checkpoints; hosted CI acceptance is not established.

- [x] Clean-checkout setup/data/train/eval/bench/test/lint: the separate native-Linux source clone recorded in [clean-checkout.json](../reports/clean-checkout.json) passes the literal chain with a fresh Python environment, fresh immutable candidates and automatically built/source-verified run-specific ML image. No inherited model/image override or pre-existing run candidate/image is accepted. Actual Kafka/HTTP/SSE benchmark and complete declared tests/lint pass with unchanged source and explicit simulator opt-in. [Run-isolated evidence](../reports/runs/clean-60fd3a8/) retains measurements, raw timings and test receipts. Host prerequisites and vendor caches are not a pristine OS or primary AMLworld effectiveness claim; later source changes still need their relevant verification.
- [x] Safe model loading and manifest/schema verification: enforced in the active service; legacy pickle sources/bundles retired. [Artifact tests](../reports/security-python-tests.json) and [unsafe-call gate](../reports/unsafe-paths.json) pass. Integrity hashes are not artifact publisher signatures.
- [ ] Complete leakage-audited benchmark results: simulated temporal/entity and PaySim temporal reports exist; full-network AMLworld remains unmeasured and bounded cohorts are explicitly not estimable.
- [ ] Real message-passing GNN, low-FPR ablation and latency evidence: GATv2/NeighborLoader, safe export, ablations and a measured model-only harness exist; full load/README gates remain.
- [x] Generated README metrics and local load percentiles: tables are rendered from JSON; [actual-network benchmark](../reports/latency-pipeline.json) measures individual ML HTTP and Kafka-producer-to-SSE requests under steady/burst load with bootstrap intervals. Local hot-account traffic is not deployment-scale capacity; the unselected neural path and separate component percentiles remain unmeasured.
- [x] Degradation, idempotency, DLQ and audit chain: the [current complete real-stack gate](../reports/platform-tests.json) passes after the public Spring/Kafka migration and explicit current-schema model selection. It includes healthy scoring, duplicate delivery, DLQ, injected ML outage, internal hold/review and audit integrity. Unit-only Java passes cannot satisfy this gate. This is local synthetic fixture evidence, not deployment-scale certification.
- [x] Authenticated investigator browser workflow: [demo receipt](../reports/frontend-platform.json) and [real Keycloak/Nginx receipt](../reports/frontend-oidc.json) pass complete analyst notes, supervisor release, audit and policy writes on both viewports, plus auditor read-only/reload. OIDC additionally rejects forged callback state and verifies provider logout; [Java acceptance](../reports/oidc-java-tests.json) rejects the application's password grant. No skips or flaky retries; source is verified against the checkout. Transactions and users are ephemeral fixtures. The [separate local Compose smoke](../reports/live-local-stack.json) verifies its declared same-timestamp fixture; cross-partition ordering and production identity deployment remain open.
- [ ] Authentication/secrets/supply-chain gates: negative security tests and complete current browser/stack acceptance pass. The current-source [local aggregate security gate](../reports/security-gate.json) passes all ten checks, including same-image no-socket archive scans and refreshed Java integration evidence. Hosted [Security](https://github.com/anmoliot/MuleNet/actions/runs/48934748731) and [Verification](https://github.com/anmoliot/MuleNet/actions/runs/48934748747) for the prior published checkpoint failed before completion on Maven Central HTTP 429; later source changes still need fresh green hosted runs. Historical provider rotation is operator-attested; existing-installation rotation is not independently verified. Local receipt aggregation is not production approval.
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
