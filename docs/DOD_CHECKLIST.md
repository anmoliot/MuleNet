# Definition of Done: Not Complete

Hosted [Verification](https://github.com/anmoliot/MuleNet/actions/runs/52993157347)
and [Security](https://github.com/anmoliot/MuleNet/actions/runs/52993157350)
passed at `c7833592d4a776b80a1f75be943c4194bc5dc8e5`. Acceptance included
clean checkout, both Python platforms, Java integration, demo, console and
public-site checks, backend and ML runtime images, dependency and source
checks and Java advisories. The optional smoke-reference generation job was
skipped. These results do not cover later edits, an external deployment, or
production approval. The ordering fix was applied to the existing local
installation with [preserved immutable data](../reports/runs/phase6-local-upgrade/after.json)
and an [actual authenticated browser smoke](../reports/runs/phase6-local-upgrade/live-browser.json).

- [x] Clean-checkout setup/data/train/eval/bench/test/lint: the literal chain passed on the initial clean Ubuntu checkout at `5f81c3b`, on phase-5 hosted [Verification run 51927762426](https://github.com/anmoliot/MuleNet/actions/runs/51927762426), and on the current Phase 2 source in [Verification run 52118700481](https://github.com/anmoliot/MuleNet/actions/runs/52118700481), with fresh synthetic model/image provisioning and no inherited override. See [clean-checkout.json](../reports/clean-checkout.json), the [run-isolated reports, raw timing ledger and test receipts](../reports/runs/ci-clean-49738522991/) and the [original hosted artifact with the full Make log](https://github.com/anmoliot/MuleNet/actions/runs/49738522991/artifacts/16972115650). Raw timing and test-receipt digests verify against the generated latency report. Simulator evaluation is explicitly opt-in and does not substitute for AMLworld.
- [x] Local one-command synthetic demo: [fresh first-start receipt](../reports/runs/demo-local-20261219-v4/demo-first-up.json), [current restart/browser receipt](../reports/runs/demo-local-20261219-v4/demo-up.json) and [standalone Make verification](../reports/runs/demo-local-20261219-v4/demo-verify.json) pass after fresh training/evaluation and isolated image provisioning, including verified credential-file permissions. [Final Python coverage](../reports/runs/phase6-demo/python-final-tests.json) and [frontend guard tests](../reports/runs/phase6-demo/frontend-final-tests.json) pass. The current hosted isolated-demo job also passes in [Verification run 52118700481](https://github.com/anmoliot/MuleNet/actions/runs/52118700481). This is local/CI usability with documented host/private-directory prerequisites, not current cloud uptime, pristine-machine, or production approval.
- [x] Safe model loading and manifest/schema verification: enforced in the active service; legacy pickle sources/bundles retired. [Artifact tests](../reports/security-python-tests.json) and [unsafe-call gate](../reports/unsafe-paths.json) pass. Integrity hashes are not artifact publisher signatures.
- [ ] Complete leakage-audited benchmark results across required splits: full-network HI-Small and LI-Small USD temporal flow and GNN reports score every account and use all USD edges in each as-of graph; NeighborLoader samples message-passing neighborhoods and training seeds as disclosed in the reports. The fixed entity-disjoint split remains not estimable, so entity generalization is not established. PaySim and local-simulator results remain separate simulated benchmarks. See [HI-Small flow](../reports/metrics-amlworld-HI-Small-temporal.json), [LI-Small flow](../reports/metrics-amlworld-LI-Small-temporal.json), [HI-Small GNN](../reports/metrics-amlworld-HI-Small-gnn-temporal.json), and [LI-Small GNN](../reports/metrics-amlworld-LI-Small-gnn-temporal.json).
- [x] Real message-passing GNN and generated low-FPR comparison: edge-aware GATv2, safe export, aligned full-network AMLworld reports, and generated ablations exist. HI-Small does not beat the flow baseline at the selected test operating point; LI-Small's point estimate is higher but uncertain. This is research evaluation only, not model promotion.
- [x] Online GNN local serving measurements: [worker](../reports/latency-gnn.json) and [signed ML HTTP and Kafka-to-SSE probe](../reports/latency-pipeline-gnn.json), with [raw timings and test receipt](../reports/runs/phase3-gnn-network/). The probe explicitly selects the neural simulator path in an isolated container; no model was promoted.
- [x] Local open-loop load: [graph-tabular](../reports/latency-pipeline-open.json) and [GNN](../reports/latency-pipeline-gnn-open.json) reports include planned-arrival delays with [raw ledgers, failed attempts and test receipts](../reports/runs/phase3-open-loop/). The earlier GNN image rejected requests. The single-pass image completed the scheduled probe without changing the offered rates or concurrency limit.
- [ ] Sustained deployment-scale capacity remains unmeasured. Short local hot-account waves do not establish this.
- [x] Generated README metrics and local load percentiles: tables are rendered from JSON; the [graph-tabular benchmark](../reports/latency-pipeline.json) and isolated neural probe measure individual ML HTTP and Kafka-producer-to-SSE requests under steady/burst load with bootstrap intervals. Separate component percentiles remain unmeasured.
- [x] Degradation, idempotency, DLQ and audit chain: the [expanded complete real-stack gate](../reports/platform-tests.json) passes after the public Spring/Kafka migration and the additive observation-order change, with explicit current-schema model selection. It includes healthy scoring, duplicate delivery, DLQ, injected ML outage, internal hold/review, audit integrity, cross-partition late events, causal/immutable snapshots and real PostgreSQL upgrade/rollback checks. Unit-only Java passes cannot satisfy this gate. This is local synthetic fixture evidence, not deployment-scale certification or existing-installation migration proof.
- [x] Authenticated investigator browser workflow: [demo receipt](../reports/frontend-platform.json) and [real Keycloak/Nginx receipt](../reports/frontend-oidc.json) pass complete analyst notes, supervisor release, audit and policy writes on both viewports, plus auditor read-only/reload. OIDC additionally rejects forged callback state and verifies provider logout; [Java acceptance](../reports/oidc-java-tests.json) rejects the application's password grant. No skips or flaky retries; source is verified against the checkout. Those transactions/users are ephemeral fixtures. The [older local Compose smoke](../reports/live-local-stack.json) remains historical; the [new existing-installation browser smoke](../reports/runs/phase6-local-upgrade/live-browser.json) separately verifies preserved local identity login, healthy scoring, late events, immutable earlier results, duplicate API submission, SSE and logout after upgrade. It does not certify distinct Kafka partitions in that installation or production identity/MFA/TLS controls.
- [x] Authentication/secrets/supply-chain gates for the current Phase 2 source: hosted [Security run 52121229135](https://github.com/anmoliot/MuleNet/actions/runs/52121229135) passes backend and ML runtime-image scans with no severity exclusions, source/dependency/history checks, and authenticated NVD-backed Java advisory scan. Hosted [Verification run 52121229248](https://github.com/anmoliot/MuleNet/actions/runs/52121229248) passes both Python platforms, Java/Testcontainers, browser/demo/site, and clean-checkout acceptance. Negative authenticated-boundary tests and local full Java integration pass. Historical credential rotation is operator-attested, not independently verified. This is not production approval, a publisher signature, or deployment-scale certification.
- [x] Research documentation: [architecture and measured boundaries](ARCHITECTURE.md), [decisions](DECISIONS.md), [baseline dispositions](AUDIT.md#current-dispositions), [threat model](THREAT_MODEL.md), [model card](MODEL_CARD.md), [runbook](RUNBOOK.md) and [privacy](PRIVACY.md). The [traceability receipt](../reports/repository-hygiene.json) checks coverage and links, not remediation.
- [ ] Outstanding controls: independent historical exposure review, retention and erasure work, and transport protection for the local plaintext broker. These remain partial in the audit. Separate component latency and public application deployment are not certified by the research gates.

The [HI-Small](../reports/metrics-amlworld-HI-Small-entity.json) and
[LI-Small](../reports/metrics-amlworld-LI-Small-entity.json) entity reports
replay the original whole-component assignment and report class support, not
performance. The HI-Small support bound rules out any qualifying assignment
under this protocol. The LI-Small bound is inconclusive; its fixed test
partition has no positives. The benchmark generalization item stays open.

The GNN network checkpoint `752ee48` passed hosted
[Verification](https://github.com/anmoliot/MuleNet/actions/runs/52988119524)
including the literal clean-checkout Make chain and both network probes, and
[Security](https://github.com/anmoliot/MuleNet/actions/runs/52988119797).
These checks do not cover subsequent source changes.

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
