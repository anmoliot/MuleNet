# Definition of Done: Not Complete

Do not treat feature-foundation unit tests as production readiness. The work is
still implementing and verifying the remaining phases. Public benchmark inputs
have supplier metadata/hash receipts. Hosted [Verification](https://github.com/anmoliot/MuleNet/actions/runs/49993005215)
and [Security](https://github.com/anmoliot/MuleNet/actions/runs/49993005148)
both pass for published checkpoint `0a8de7c`, including the clean-checkout chain
and Java advisory scan. The ordering fix is now applied to the existing local
installation with [preserved immutable data](../reports/runs/phase6-local-upgrade/after.json)
and an [actual authenticated browser smoke](../reports/runs/phase6-local-upgrade/live-browser.json).
The newer observation tools require their own hosted acceptance. Neither a green
checkpoint nor this loopback deployment establishes whole-project completion.

- [x] Clean-checkout setup/data/train/eval/bench/test/lint: the fresh hosted Ubuntu checkout of commit 5f81c3b48762daf334d2a4f914e410854cdf9c22 passed the literal chain from an initially clean tree. It created fresh immutable candidates and a run-specific source/OS-lock-verified ML image, with no inherited model/image override. See [clean-checkout.json](../reports/clean-checkout.json), the [run-isolated reports, raw timing ledger and test receipts](../reports/runs/ci-clean-49738522991/) and the [original hosted artifact with the full Make log](https://github.com/anmoliot/MuleNet/actions/runs/49738522991/artifacts/16972115650). Raw timing and test-receipt digests verify against the generated latency report. The README still uses its explicitly recorded earlier measurement, not manually substituted faster values. Simulator evaluation is explicitly opt-in and does not substitute for AMLworld.
- [x] Local one-command synthetic demo: [fresh first-start receipt](../reports/runs/demo-local-20261219-v4/demo-first-up.json), [current restart/browser receipt](../reports/runs/demo-local-20261219-v4/demo-up.json) and [standalone Make verification](../reports/runs/demo-local-20261219-v4/demo-verify.json) pass after fresh training/evaluation and isolated image provisioning, including verified credential-file permissions. [Final Python coverage](../reports/runs/phase6-demo/python-final-tests.json) and [frontend guard tests](../reports/runs/phase6-demo/frontend-final-tests.json) pass. This is local usability with documented host/private-directory prerequisites, not whole Phase 6, current cloud uptime, pristine-machine, OIDC or production-security approval. The new hosted demo job requires its own acceptance.
- [x] Safe model loading and manifest/schema verification: enforced in the active service; legacy pickle sources/bundles retired. [Artifact tests](../reports/security-python-tests.json) and [unsafe-call gate](../reports/unsafe-paths.json) pass. Integrity hashes are not artifact publisher signatures.
- [ ] Complete leakage-audited benchmark results: full-network HI-Small and LI-Small USD temporal flow reports now score every edge/account without sampling; the fixed entity-disjoint split remains not estimable, so entity generalization is not established. PaySim and local-simulator results remain separate simulated benchmarks. See [generated full-network reports](../reports/metrics-amlworld-HI-Small-temporal.json) and [LI-Small report](../reports/metrics-amlworld-LI-Small-temporal.json).
- [ ] Real message-passing GNN, low-FPR ablation and latency evidence: GATv2/NeighborLoader, safe export, ablations and a measured model-only harness exist; full load/README gates remain.
- [x] Generated README metrics and local load percentiles: tables are rendered from JSON; [actual-network benchmark](../reports/latency-pipeline.json) measures individual ML HTTP and Kafka-producer-to-SSE requests under steady/burst load with bootstrap intervals. Local hot-account traffic is not deployment-scale capacity; the unselected neural path and separate component percentiles remain unmeasured.
- [x] Degradation, idempotency, DLQ and audit chain: the [expanded complete real-stack gate](../reports/platform-tests.json) passes after the public Spring/Kafka migration and the additive observation-order change, with explicit current-schema model selection. It includes healthy scoring, duplicate delivery, DLQ, injected ML outage, internal hold/review, audit integrity, cross-partition late events, causal/immutable snapshots and real PostgreSQL upgrade/rollback checks. Unit-only Java passes cannot satisfy this gate. This is local synthetic fixture evidence, not deployment-scale certification or existing-installation migration proof.
- [x] Authenticated investigator browser workflow: [demo receipt](../reports/frontend-platform.json) and [real Keycloak/Nginx receipt](../reports/frontend-oidc.json) pass complete analyst notes, supervisor release, audit and policy writes on both viewports, plus auditor read-only/reload. OIDC additionally rejects forged callback state and verifies provider logout; [Java acceptance](../reports/oidc-java-tests.json) rejects the application's password grant. No skips or flaky retries; source is verified against the checkout. Those transactions/users are ephemeral fixtures. The [older local Compose smoke](../reports/live-local-stack.json) remains historical; the [new existing-installation browser smoke](../reports/runs/phase6-local-upgrade/live-browser.json) separately verifies preserved local identity login, healthy scoring, late events, immutable earlier results, duplicate API submission, SSE and logout after upgrade. It does not certify distinct Kafka partitions in that installation or production identity/MFA/TLS controls.
- [x] Authentication/secrets/supply-chain gates at the recorded checkpoint: complete hosted Security and Verification pass for `0a8de7c`, including source/dependency/history checks, runtime image scans, frontend verification/scan and the authenticated NVD-backed Java advisory scan. [Unchanged hosted advisory/SBOM/retry evidence](../reports/runs/ci-security-49993005148/) is retained with its original artifact digest in the execution log. Negative authenticated-boundary tests pass. Newer tooling needs fresh CI; existing-installation credential rotation remains operator-attested, not independently verified. This is not a production approval or a claim that old root receipt aggregation certifies later source.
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
