# Evidence-Based Audit

Baseline: `85b10e6e5df87f6ce7f44bb2ea6e12e66d65cf8a` (origin/main).
The configured workspace was absent; a clean copy was cloned from the named
remote. Earlier local uncommitted files were not recovered. Scope: source,
configuration, migrations, tests, notebook source, tracked metrics/model metadata.
Findings in the baseline table were OPEN unless identified as a corrected suspicion.
Later remediation is tracked below and in DOD_CHECKLIST.md. Static inspection
is not a passing runtime test. Historical numbers quoted here are disputed source
claims/configuration, not newly measured performance.

## Findings

Root-cleanup follow-up: a provider credential was missed by the original audit
and default Gitleaks rules. This is a real coverage gap, not a clean-history claim.
The retired `render.yaml:34` at baseline history commit
`cc68c1159c1e37a6d579634d8a76dba6cfad98b8` contains `- key: NEO4J_PASSWORD`,
followed by a literal value. The value is intentionally not quoted. The expanded
redacted history scan now detects it. Source removal is complete. The repository
owner has operator-attested rotation in the Render dashboard; independent
provider API evidence and a full access-log review are unavailable here. See
[security exceptions](SECURITY_EXCEPTIONS.md).

The operator also identified the stale root-file inventory. `pytest.ini:1`
contains `[pytest]`, taking precedence over the newer pyproject configuration;
`MuleNet_Kaggle_Trainer.ipynb:121` calls the retired
`ml_service/training/retrain_models.py`. These competing execution paths,
unsupported pitch/metric documents and the outdated deployment definition are
removed. `scripts/check_repo_hygiene.py` checks for their reintroduction.

P0: immediate exposure/unsafe operation. P1: substantial correctness/security risk.
P2: reproducibility/operability gap. Evidence is an exact source substring at the
specified line. Fix phase is planned work, not a completed remediation.

| ID | Severity | Finding / impact | File:line | Evidence | Fix Phase |
|---|---|---|---|---|---|
| A001 | P1 | Offline GNN training uses random tanh features and ridge W2, with no adjacency/message passing. | `ml_service/training/train_and_test.py:202` | `H = np.tanh(Xg @ W1)` | 2 |
| A002 | P1 | Two added columns (pr and bw), NOT all three, copy pass-through. deg is a distinct degree ratio. Corrected suspicion. | `ml_service/training/train_and_test.py:191` | `pr = (X[:, 4] * 300.0) / 300.0` | 1, 2 |
| A003 | P1 | Pass-through inverted: receiver-only sink scores one. Also repeated in preprocess.py. | `ml_service/training/train_and_test.py:107` | `pt_rate = min(total_recv / max(total_sent, 1.0), 1.0)` | 1 |
| A004 | P1 | Count entropy uses global normalization, not local amount-weighting. With unique originators it is determined by incoming count; actual dataset collinearity is unmeasured. | `ml_service/training/train_and_test.py:95` | `max_entropy = np.log2(max(df["nameOrig"].nunique(), 2))` | 1 |
| A005 | P1 | Labels and features use the same whole-input edges before random split, encoding later drainage rather than predicting future-only events. | `ml_service/training/train_and_test.py:73` | `dest_fraud = set(df.loc[df["isFraud"] == 1, "nameDest"])` | 1 |
| A006 | P1 | Raw edge sampling destroys connected transaction histories before account aggregation. | `ml_service/training/train_and_test.py:69` | `df = df.sample(max_rows, random_state=42)` | 1 |
| A007 | P1 | Threshold maximizes F1 using TEST labels, not VAL. | `ml_service/training/train_and_test.py:234` | `p = precision_score(y_test, hard, zero_division=0)` | 2, 3 |
| A008 | P1 | Latency is amortized batch duration, not single-row percentiles or end-to-end latency. | `ml_service/training/train_and_test.py:227` | `latency_ms = (time.perf_counter() - t0) * 1000 / len(X_test)` | 3 |
| A009 | P1 | IsolationForest evaluation discards continuous ranking through hard labels. Serving does use score_samples; paths differ. | `ml_service/training/train_and_test.py:285` | `iso_pred = iso_model.predict(X_test)` | 2 |
| A010 | P1 | Fixed contamination assumption rather than unsupervised ranking plus validation-only policy. | `ml_service/training/train_and_test.py:170` | `contamination=0.1` | 2 |
| A011 | P1 | Missing/failed real-data load silently changes experiment to synthetic without explicit opt-in. | `ml_service/training/train_and_test.py:133` | `X, y = _generate_training_data(n_samples=12000)` | 1, 2 |
| A012 | P1 | Missing XGBoost silently changes model family. | `ml_service/training/train_and_test.py:39` | `from sklearn.ensemble import GradientBoostingClassifier` | 2 |
| A013 | P0 | Pickle artifact loading can execute code; no hash/schema manifest verification precedes it. | `ml_service/ml_models.py:124` | `self.model = pickle.load(f)` | 2, 5 |
| A014 | P1 | Trainer imports generator/feature names from serving, not shared as-of feature computation. | `ml_service/training/train_and_test.py:26` | `_generate_training_data,` | 1 |
| A015 | P1 | Offline PaySim trainer log-transforms money but serving scales raw amounts; canonical preprocess is not invoked here. | `ml_service/ml_models.py:182` | `X_scaled = self.scaler.transform(X)` | 1, 2 |
| A016 | P1 | Offline tanh/ridge+bias artifacts served with bias truncation, ReLU, default random attention and neighbor aggregation. | `ml_service/ml_models.py:284` | `W2 = W2[:self.hidden_dim]` | 2 |
| A017 | P1 | At the audited baseline, the NumPy serving path performed neighbor aggregation but no PyG/NeighborLoader temporal GNN existed. Phase 2 later added a separate full-network AMLworld research evaluator; the legacy implementation remains distinct. | `ml_service/ml_models.py:485` | `X_agg[i] = 0.5 * X[i] + 0.5 * agg` | 2 |
| A018 | P1 | GNN serving uses batch-dependent money normalization; time decay also uses wall clock, not event as-of. | `ml_service/ml_models.py:541` | `col_max = X[:, col_idx].max()` | 1, 2 |
| A019 | P1 | Synthetic target-conditional feature sampling creates trivial separability, not history-derived topology validation. | `ml_service/ml_models.py:89` | `pass_through = min(0.6 + abs(rng.normal(0.2, 0.1)), 1.0)` | 1, 3 |
| A020 | P1 | README combines separate PaySim and synthetic cohorts, attributing synthetic FastPath scores to GNN+centrality. | `ml_service/training/metrics.json:94` | `"model_type": "GradientBoosting"` | 3, 8 |
| A021 | P1 | Perfect synthetic result stored by FastPath evaluation, not a graph ablation; matching JSON under trained_models. Producer inferred by schema, not reproduced. | `ml_service/training/metrics.json:4` | `"roc_auc": 1.0` | 3, 8 |
| A022 | P1 | Separate PaySim metadata lacks data hash, split indices, saved predictions and CIs. No producer found in tracked Python/notebook source. | `ml_service/trained_models/model_metadata.json:22` | `"pr_auc": 0.0407` | 3, 8 |
| A023 | P1 | Recovery claim is illustrative/self-seeded, not measured bank interception. DataSeeder implements one example, not the documented batch. | `backend/src/main/java/com/mulenet/api/config/DataSeeder.java:92` | `demo.setRecoveryEstimate(198000.0);` | 3, 8 |
| A024 | P1 | Registry hits are locally seeded and complaint counts simulated; optional AbuseIPDB lookup is not direct I4C/NCRP access. | `ml_service/external_intel.py:117` | `ncrp_complaints = 3  # simulated count` | 4, 8 |
| A025 | P1 | Claimed Platt calibration is fixed sigmoid, not fitted calibration; fusion weights hand-set, not learned stacking. | `ml_service/ml_models.py:740` | `scaled = 100.0 / (1.0 + math.exp(-0.08 * (raw_score - 45.0)))` | 2 |
| A026 | P1 | Merchant ensemble adds an extra rule-shaped uplift; no selection/ablation evidence. | `ml_service/agent_loop.py:96` | `+ pattern_score` | 2, 3 |
| A027 | P1 | Without truth, demo invents false positives and exposes numeric confusion/cost metrics. | `ml_service/agent_loop.py:162` | `fp = max(0, round(len(flagged) * 0.05))` | 3 |
| A028 | P1 | Cluster allocation precedes prevalence calculation; even zero ratio requests a positive and cashout nodes expand denominator. | `ml_service/razorpay_simulator.py:44` | `target_mules = max(1, int(n_beneficiaries * mule_ratio))` | 1 |
| A029 | P1 | Simple graph overwrites repeated account pairs; counters/edges diverge and global graph has no TTL/node cap. | `ml_service/graph_builder.py:165` | `GLOBAL_GRAPH.add_edge(` | 1, 4 |
| A030 | P1 | Base features include future/global edges and device/complaint degrees; only auxiliary windows filter time. | `ml_service/graph_builder.py:226` | `out_deg = G.out_degree(node)` | 1 |
| A031 | P1 | Historical queries can use current Redis aggregates without as-of/version check; outage changes implementation. | `ml_service/graph_builder.py:255` | `cached = REDIS_CONN.hgetall(f"features:{acct_id}")` | 1, 4 |
| A032 | P0 | ML verifier accepts any nonempty bearer text; no signature/issuer/audience/expiry/roles. | `ml_service/main.py:42` | `if not token:` | 5 |
| A033 | P0 | Analyze/predict/retrain/graph and SSE omit even that verifier; published ML port bypasses Spring. | `ml_service/main.py:74` | `def analyze_graph(request: IntakeRequest):` | 5 |
| A034 | P1 | Seed has no admin/demo-profile guard. Unauthenticated seed is NOT confirmed: both security chains require authentication by default. | `backend/src/main/java/com/mulenet/api/controller/DemoController.java:19` | `public ResponseEntity<?> seedDemo() {` | 5 |
| A035 | P1 | Application startup seeds demo cases/watchlists regardless of demo profile. | `backend/src/main/java/com/mulenet/api/config/DataSeeder.java:28` | `seedWatchlist();` | 5 |
| A036 | P0 | Committed default credentials; production randomization still logs generated secrets. | `backend/src/main/java/com/mulenet/api/config/DataInitializer.java:74` | `System.err.println("Generated secure bootstrap credential: " + username + " / " + passwordToUse);` | 5 |
| A037 | P1 | Public signing-key default accepted outside prod guard. Full history has NOT been scanned with gitleaks. | `backend/src/main/java/com/mulenet/api/config/JwtUtil.java:35` | `if (activeProfiles != null && activeProfiles.contains("prod")) {` | 5 |
| A038 | P1 | Spring SSE DOES have method role guards, but streams broadcast globally without tenant/assignment scope. | `backend/src/main/java/com/mulenet/api/service/NotificationService.java:153` | `for (SseEmitter emitter : streamEmitters) {` | 5 |
| A039 | P1 | Query-string JWT for Spring SSE can leak via access logs; ML SSE is unauthenticated. | `frontend/src/App.jsx:376` | `const url = `${API}/api/notifications/subscribe?token=${token}`;` | 5, 7 |
| A040 | P1 | Credentialed Spring CORS accepts all origin patterns. | `backend/src/main/java/com/mulenet/api/config/SecurityConfig.java:67` | `config.setAllowedOriginPatterns(Collections.singletonList("*"));` | 5 |
| A041 | P1 | Security chains use different property names and can overlap when only app.security.oauth2.enabled is configured. | `backend/src/main/java/com/mulenet/api/config/SecurityConfig.java:25` | `@ConditionalOnProperty(name = "OAUTH2_ENABLED", havingValue = "false", matchIfMissing = true)` | 5 |
| A042 | P1 | Failed Kafka processing acknowledged with no DLQ; persistence/decisions lack transactional deduplication. | `backend/src/main/java/com/mulenet/api/kafka/KafkaConsumerService.java:112` | `acknowledgment.acknowledge();` | 4 |
| A043 | P1 | Java/Python consumers use different topics; Python worker not launched by ML Docker CMD. | `backend/src/main/java/com/mulenet/api/kafka/KafkaConsumerService.java:50` | `@KafkaListener(topics = "mule-events", groupId = "mulenet-backend-group")` | 4 |
| A044 | P1 | Fixed long retries, no circuit breaker/degraded policy. Compose ML_SERVICE_URL differs from app.ml-service.url read here. | `backend/src/main/java/com/mulenet/api/service/MlService.java:66` | `throw new RuntimeException("ML service unavailable after retries", e);` | 4 |
| A045 | P1 | Auto-executable freeze recommendation lacks max hold/release scheduler/appeal/cost validation; not a verified bank intervention. | `backend/src/main/java/com/mulenet/api/service/PolicyEngine.java:142` | `decision.put("auto_executable", score >= freezeThreshold);` | 4 |
| A046 | P1 | Thresholds mutable without versions/order validation; SSE separately duplicates fixed thresholds. | `backend/src/main/java/com/mulenet/api/service/PolicyEngine.java:246` | `this.freezeThreshold = newThresholds.get("freeze_threshold");` | 4 |
| A047 | P1 | Closed/frozen feedback treated as fraud for every case account; active objects retrained without adjudication/poisoning guard. | `ml_service/celery_app.py:52` | `label = 1 if status in ["FROZEN", "CLOSED"] else 0` | 4 |
| A048 | P1 | Unbounded process-local audit map, not durable/hash-chained. DB AuditLog also has no chain fields. | `ml_service/main.py:53` | `AUDIT_RUNS = {}` | 4, 5 |
| A049 | P1 | Raw account/device identifiers stored/broadcast and raw Kafka payload logged; no tokenization boundary here. | `backend/src/main/java/com/mulenet/api/kafka/KafkaConsumerService.java:53` | `logger.info("Received Kafka message on topic mule-events: {}", record.value());` | 5 |
| A050 | P2 | Python dependency ranges, no torch/PyG; npm lock and Maven BOM do exist. Not all dependencies are wholly unpinned. | `ml_service/requirements.txt:1` | `fastapi>=0.110.0` | 5, 6 |
| A051 | P2 | Zookeeper/plaintext Kafka, host-published stores, root-default ML image/fixed sleep; no verified health-gated stack. | `docker-compose.yml:36` | `KAFKA_ZOOKEEPER_CONNECT: zookeeper:2181` | 4, 5, 6 |
| A052 | P2 | Celery handles retraining, Kafka ingestion: distinct functions, not automatically duplicate queues. Tasks currently carry user Authorization. | `ml_service/celery_app.py:25` | `def retrain_models_task(self, authorization_header):` | 4 |
| A053 | P2 | Existing CI lacks eval reports, coverage/security/image/stack gates; second lint pass is advisory. | `.github/workflows/python-package-conda.yml:34` | `flake8 . --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics` | 6 |
| A054 | P1 | External AML reservoir sample destroys topology, ignores time/bank namespaces and labels feature edges. IBM data are simulated, not real bank outcomes. | `ml_service/external_benchmark.py:102` | `reservoir[j] = row` | 1, 3 |
| A055 | P1 | ML SSE generates its own anomaly flag/features and score bonus; not persisted live Kafka decisions. | `ml_service/main.py:513` | `raw_score = fp_prob * 45 + ad_prob * 35 + (30 if is_anomaly else 5)` | 2, 7, 8 |
| A056 | P2 | Retraining driver imports missing tracked modules; advertised routine cannot run as shipped. | `ml_service/training/retrain_models.py:8` | `from train_xgboost import main as train_xgboost` | 2, 6 |
| A057 | P1 | Separate cold-start monitor advice does not override main pipeline's scored action. | `ml_service/agent_loop.py:202` | `"action": "MONITOR_ONLY",` | 4 |
| A058 | P1 | Merchant demo uses unprefixed nodes but analytics filters for account: nodes, losing rings/components. | `ml_service/graph_analytics.py:141` | `and u.startswith("account:") and v.startswith("account:")` | 1, 7 |
| A059 | P2 | Optional SHAP/fallback attribution not always SHAP; FastPath TreeExplainer uses raw X instead of scaled input. | `ml_service/ml_models.py:246` | `shap_vals = explainer.shap_values(X)` | 2, 7 |
| A060 | P1 | Timestamp is a string; invalid dates become wall-clock now. Demo counts/thresholds and batch size unbounded. | `ml_service/graph_builder.py:99` | `return datetime.datetime.utcnow()` | 1, 5 |

## Metric Lineage

`training/train_and_test.py::main -> evaluate` writes
`ml_service/training/metrics.json`. That report declares SYNTHETIC and
GradientBoosting; values match `trained_models/metrics.json`. It does not evaluate
GraphNeuralScorer. README's synthetic topology/GNN attribution is unsupported.
Historical script provenance is inferred from matching structure; no run was
reproduced and authorship cannot be proven from the JSON alone.

`trained_models/model_metadata.json` separately declares PaySim/XGBoost. Neither
report includes saved predictions, data hash, split indices, CI, or a reproducible
environment. No producer for the separate PaySim metadata was found in tracked
Python/notebook source. The README combines distinct cohorts, not one experiment.
Do not deserialize the legacy pickles to investigate their provenance.

The reported latency is amortized synthetic batch timing, not a single-row,
HTTP, or Kafka-to-SSE benchmark. Fast/deep latency bounds lack harness evidence.
METRICS_REPORT calls PaySim real-world and claims temporal separation; inspected
training code aggregates the entire input then randomly splits accounts. This
is missing/countervailing evidence, not proof about every historical experiment.

Recovery figures in README/METRICS_REPORT are illustrative. DataSeeder creates a
single example with fixed scores and an estimated recovery; it cannot reproduce
the documented batch or prove funds were intercepted or returned.

## GNN Location

The historical baseline contained the offline ridge trainer at
`training/train_and_test.py::train_gnn_weights`; the legacy NumPy
`ml_models.py::GraphNeuralScorer` is a separate implementation and is not the
model evaluated below. Phase 2 added `ml_service/eval/amlworld_gnn.py`, which
builds full temporal-window graphs, uses PyG `NeighborLoader` and the edge-aware
GATv2 model, exports safe state/TorchScript artifacts, and evaluates all test
accounts against aligned XGBoost flow baselines. Generated evidence is in the
[HI-Small report](../reports/metrics-amlworld-HI-Small-gnn-temporal.json) and
[LI-Small report](../reports/metrics-amlworld-LI-Small-gnn-temporal.json).
Results are mixed: HI-Small favors the baseline on the selected test operating
point; LI-Small has a higher GNN point estimate with substantial uncertainty.
This is offline research evaluation, not a replacement for the online serving
model. The later [network measurement](../reports/latency-pipeline-gnn.json)
uses a simulator bundle in isolated containers, not an AMLworld deployment.
The [HI-Small](../reports/metrics-amlworld-HI-Small-entity.json) and
[LI-Small](../reports/metrics-amlworld-LI-Small-entity.json) component audits
retain null performance. Entity-disjoint generalization, typology slices and
cash-out lead time remain unestablished for these inputs.

## Baseline Verification Limits and Acceptance

No legacy model loading/training, database mutation, demo seeding or freeze was
invoked during the historical audit. Later execution evidence is recorded in
`CHANGELOG_AGENT.md`: hosted phase-5 security and verification workflows passed,
and full-network HI/LI AMLworld temporal GNN reports were generated. The current
GNN reports do not close entity-disjoint generalization, per-typology or
cash-out evaluation, deployment-scale capacity, or
production readiness. Audit findings above retain their original code evidence;
their current remediation state must be checked against the later phase evidence
and source rather than inferred from this historical snapshot.

Original baseline-audit acceptance: every table row resolves to an actual
file:line quotation and the initial audit diff was docs-only. The architecture
diagram records competing event paths; current measured latency is rendered from
reports, while unsupported stages remain unmeasured. Later execution evidence
belongs in CHANGELOG_AGENT.md, not an ungenerated performance claim.

## Investigator Workflow Follow-up

These are later local findings/remediations, not changes to the historical
baseline evidence above. Passing local tests do not imply production approval.

| ID | Severity | Finding and Evidence | Current Disposition |
|---|---|---|---|
| WF-01 | P1 | The prior guard used `response.sendError(429)`, allowing an error redispatch to replace throttling with an auth rejection. Current `backend/src/main/java/com/mulenet/api/platform/RequestGuards.java:14` uses `response.setStatus(status);` and fixed no-store JSON. | Closed locally: real HTTP status/header/body and negative boundary checks in [platform tests](../reports/platform-tests.json). Login allowance unchanged. |
| WF-02 | P1 | Explicit policy changes previously called the bootstrap-capable lock before checking version zero. Current `backend/src/main/java/com/mulenet/api/platform/PlatformService.java:186` calls `lockTenantRow(tenant);` instead. | Closed locally: `PlatformIntegrationTest.java:52` tests first save, stale conflict, one policy row and one audited change; [receipt](../reports/platform-tests.json). |
| WF-03 | P1 | The original mobile suite exhausted the shared demo login budget. Skipping mobile mutations only weakened coverage. Current `frontend/tests/platform.spec.js` waits for the bounded server Retry-After before one explicit resubmission; both projects execute full workflows. | Closed locally: [demo browser receipt](../reports/frontend-platform.json) requires every flow on both viewports, no skips/retries, checkout parity and fresh output. Separate [Keycloak acceptance](../reports/frontend-oidc.json) verifies the non-demo identity path locally. Production identity deployment remains open. |
| WF-04 | P1 | The pinned frontend base had vendor-fixable Alpine advisories. `frontend/Dockerfile:10` now runs `apk upgrade --no-cache`, with an explicit cache epoch. | Closed for the measured image: [smoke](../reports/frontend-image.json) and [raw scan](../reports/trivy-frontend.json) match image identity; no vulnerability exclusions. |
| WF-05 | P1 | A fresh npm audit found the Windows batch-spawn advisory in transitive cross-spawn. Generated `frontend/package-lock.json:1792` now resolves `cross-spawn-7.1.2.tgz`. | Closed locally: [npm audit](../reports/npm-audit.json), lint and patched-lockfile browser verification pass; [maintainer advisory](https://github.com/advisories/GHSA-ghv9-86vm-4v8m). |
| WF-06 | P2 | The prior default CORS origins omitted Vite's configured port. Current `backend/src/main/resources/application-platform.properties:12` and `.env.example:28` explicitly include `http://localhost:5180,http://127.0.0.1:5180`; the realm registers exact callback/logout paths, not wildcard redirects. `docker-compose.oidc.yml:21` supplies the same browser-visible issuer origin to Nginx's CSP. | Configuration mismatch closed locally: config-parity tests and Compose validation pass. [Real Keycloak/Nginx acceptance](../reports/frontend-oidc.json) verifies callbacks, CSP, roles, logout and callback-state rejection on exact fixture origins. Full Compose startup and existing-realm migration remain open; the fixture is not that acceptance. |
| WF-07 | P1 | An explicit client-scope list without `basic` produced signed access tokens with no subject; the backend correctly rejected them as `Missing identity contract`. Current `KeycloakRealm.json:19` includes `"basic"` in `defaultClientScopes`. `frontend/src/platform/auth.mjs:41` registers `post_logout_redirect_uri` and validates the logout callback through the SDK. | Closed for fresh local imports: [OIDC Java receipt](../reports/oidc-java-tests.json) and [browser receipt](../reports/frontend-oidc.json) pass with real PKCE tokens and strict subject/issuer/audience checks retained. Existing realms require an explicit operator client update; production identity acceptance remains open. |
| WF-08 | P1 | The later hosted frontend scan failed after a fresh build; the [local repeat](../reports/runs/trivy-frontend-refresh-20261211.json) identifies vulnerable Nginx even after distribution package refresh. `frontend/Dockerfile:8` now starts with `FROM nginx:1.30.9-alpine@sha256:` and a verified immutable digest. | Closed for the measured local image: [runtime smoke](../reports/frontend-image.json), [all-severity scan](../reports/trivy-frontend.json), [real Keycloak browsers](../reports/frontend-oidc.json) and [demo browsers](../reports/frontend-platform.json) pass without skips/retries. Hosted verification remains separate; no finding is waived. [Maintainer evidence](https://nginx.org/en/security_advisories.html). |

### Historical Local Launch Observation: Stream Ordering

The local-site probe's multi-timestamp fan-in batch did not produce all expected
new decisions within its deadline. The exact rejection cause was not established
by that probe alone. Relevant historical code evidence at `c57a7fe` is
`PlatformService.java:129`: `if (ts < watermark) throw new IllegalArgumentException`
with the message `Late event requires explicit historical replay, not an altered online snapshot`.
Ingestion partitions by source-account key, while that watermark was held per
tenant. These different ordering domains require explicit investigation and a
dedicated regression before claiming acceptance. This is a Phase 4 follow-up,
not a weakened security or leakage gate.

The subsequent [local website smoke](../reports/live-local-stack.json) explicitly
uses same-timestamp synthetic transactions and verifies their actual accepted
IDs through the complete healthy path. It proves a usable local research site,
not a resolution of the preceding ordering observation or production readiness.

#### Current-Source Remediation

The unchanged handler reproduced the failure in a dedicated real-stack test:
the newer event created a healthy snapshot, but the subsequent valid older
event did not produce decisions. The [failing receipt](../reports/runs/phase4-ordering/red-ordering.json)
is retained, and its exact test revision is preserved in `a0abd03`.

Current source replaces the rejection with `boolean outOfOrder = ts < watermark;`
and `long frontier = Math.max(watermark, ts);`. The context query now requires
`event_time<=? AND observation_sequence<=?`. The additive migration's database
trigger allocates observation order with the ledger transaction; prior rows keep
an explicit unsequenced baseline. Decisions record their cutoff and late-arrival
reason without changing earlier results. Ledger UPDATE/DELETE is revoked from
the runtime role. See [the observed-data contract](PLATFORM_CONTRACT.md).

The [targeted ordering/upgrade checks](../reports/runs/phase4-ordering/ordering-tests.json)
and [expanded complete local backend suite](../reports/runs/phase4-ordering/platform-tests.json)
pass with no failed/skipped cases and unchanged source during execution. They
verify actual distinct Kafka partitions, no future-time edges in snapshots,
immutable previous decisions/cache values, prefix reconstruction, duplicate
idempotency, tenant isolation, transactional rollback and additive upgrade.
This resolves the reproduced source defect. Subsequent hosted
[Verification](https://github.com/anmoliot/MuleNet/actions/runs/49993005215) and
[Security](https://github.com/anmoliot/MuleNet/actions/runs/49993005148) pass for
`0a8de7c`. The existing local installation was then upgraded through the
privileged migration path. Its [before](../reports/runs/phase6-local-upgrade/before.json)
and [after](../reports/runs/phase6-local-upgrade/after.json) receipts preserve
ledger/decision checksums and the witnessed audit prefix, protected container
identities and data/registry mounts. The running application image identities
match the selected new builds; old rows retain their unsequenced baseline.
The [live browser smoke](../reports/runs/phase6-local-upgrade/live-browser.json)
uses existing identity data, healthy real scoring, late events and duplicate API
submissions. It does not create users, change passwords or rewrite prior results.
No global upstream completeness, production capacity, automatic DLQ replay or
retroactive reconstruction of pre-upgrade decision knowledge is claimed.
