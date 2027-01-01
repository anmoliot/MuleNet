# Architecture

## Current Research Implementation

The current path below supersedes the baseline described later. It is verified
on small local integration fixtures, not certified for bank deployment or large
graphs. The replacement React investigator console uses the authenticated
platform contracts, memory-only credentials and scoped bearer SSE. Local
desktop/mobile workflows pass against a Testcontainers stack using both explicit
demo authentication and actual Keycloak PKCE through the built Nginx image.
Decisions and identity users are synthetic/ephemeral fixtures. The OIDC driver
verifies the image source manifest and CSP, provider logout and forged callback
rejection; see [local OIDC evidence](../reports/frontend-oidc.json). The existing
local Compose installation separately passes a
[preserved-data upgrade observation](../reports/runs/phase6-local-upgrade/after.json)
and [existing-identity browser smoke](../reports/runs/phase6-local-upgrade/live-browser.json).
These do not establish fresh-machine provisioning, public production identity
deployment, MFA/TLS policy or deployment-scale capacity.

```mermaid
flowchart LR
  Caller["OIDC caller or explicit demo identity"] --> API["Spring platform API: tenant and role checks"]
  API --> Ingest["Postgres ingestion outbox"]
  Ingest --> Kafka["KRaft Kafka: mulenet.transactions"]
  Kafka --> Ledger["Tenant ledger: deduplication and event watermark"]
  Kafka --> DLQ["mulenet.transactions.dlq: encrypted rejected payload"]
  Ledger --> Context["Bounded authoritative event-time context"]
  Context --> ML["Signed internal FastAPI requests"]
  ML --> Redis["Redis: immutable tenant-scoped snapshot cache"]
  ML --> Features["Shared as-of feature package"]
  Features --> Models["Manifest-verified model candidate"]
  Models --> Policy["Versioned bounded review policy"]
  Policy --> Decision["Postgres: decisions, audit chain and outbox"]
  Decision --> Stream["Short-lived bearer SSE: tenant scoped"]
  Stream --> Caller
```

Entrypoints: backend ApiApplication with the platform profile, FastAPI
serving:create_app, scripts/reproduce.py for explicit experiments, and
model_registry.py for verified candidate selection. Model weights are mounted
read-only. A missing artifact, schema/hash mismatch or missing runtime dependency
does not trigger training. The simulator requires explicit opt-in.

Kafka partition keys include tenant and source account. Logical deduplication,
durable outbox publication and audit persistence are tested; this is not a claim
of global ordering or exactly-once external bank actions. Context is built from
the tenant ledger and cached as a complete bounded snapshot, not an unlimited
production adjacency service. An over-budget graph fails explicitly. Event time
and observation order are separate: a tenant-local sequence is allocated with the
ledger insertion, and each decision stores that prefix cutoff alongside its
event-time `as_of`. The snapshot query applies both cutoffs, so already observed
future edges and subsequently arriving older edges cannot change a previously
recorded context. The event-time frontier remains a maximum, not a completeness
watermark. Out-of-order observations are flagged and audited, not automatically
discarded. Pre-upgrade rows have an explicit unsequenced baseline. See
[the contract](PLATFORM_CONTRACT.md) for migration and reconstruction boundaries;
this does not establish global event-time completeness or deployment-scale order.

The registry checks evaluated candidates and supports graph-tabular shadow,
canary, promotion and rollback. Neural multi-version rollout is rejected until
independent deadline workers exist. GNN failure falls back explicitly to graph
tabular; unavailable ML produces a degraded rules-only internal review state,
not a manufactured probability. SOFT_HOLD has bounded expiry and release/appeal;
it does not freeze a bank account or recover money.

Current APIs are rooted at /api/v1: transactions, decisions and decision actions,
notes, appeal, feedback/export, replay, policy, audit, health, str-draft,
stream-token and authenticated events. Demo login and /api/demo/seed require the
explicit demo profile; seeding also requires admin. Internal ML exposes signed
snapshot, score, readiness, metrics and contract operations. Refer to the actual
PlatformController, DecisionStream and contracts/ml-openapi.json for schemas.

Current persistence is the platform_* schema in the later Flyway migrations;
historical tables remain for non-destructive upgrades but the runtime role cannot
access them. Raw identifiers are tokenized at ingestion, sensitive retained
content is encrypted, and protected policy/audit records are immutable. External
audit-head witnessing, complete retention/erasure and production identity approval
remain unfinished. See PLATFORM_CONTRACT.md for precise limitations.

### Current Measurement Boundary

Single-row graph-tabular model-only percentiles are generated in
[reports/latency.json](../reports/latency.json). A separate local GNN worker
measurement, including 3-hop ego inference and IPC, is generated in
[reports/latency-gnn.json](../reports/latency-gnn.json). Both are rendered into
the README. These measurements exclude feature/context access, HTTP, Kafka,
policy and SSE. The current measured network boundaries are rendered below when
a successful benchmark report exists. Unmeasured component stages remain
explicitly empty; total-path percentiles cannot be decomposed into per-stage
percentiles. Neither integration-test duration nor batch duration is a
substitute. No target budget or production SLO is asserted. The baseline table
later in this document is historical.

Backend timers cover snapshot HTTP, score HTTP and Kafka processing with bounded
stage/outcome labels. Framework histogram bucket boundaries add their fixed le
label. Prometheus access is authenticated and role-gated. Structured stage logs
include scoped correlation IDs without transaction bodies or credentials; these
are not yet complete cross-service OpenTelemetry traces. Live collector/dashboard
deployment remains pending. Histogram availability does not establish measured
component percentiles in the table.

Closed-loop network rows start at the client operation. Open-loop rows start
at the planned arrival, before dispatch and transaction preparation. Each
scheduled request has its own execution slot. Both modes require the signed
scoring path and both committed account decisions over SSE for transaction
timings. The fixed-rate waves share a hot account on one host. The request
bootstrap does not account for that dependence, and a short higher-rate wave
does not establish the sustainable rate of a deployment.

The ML service now holds bounded, expiring per-tenant/model/reference observation
windows. A required manifest-verified TRAIN-only reference anchors feature and
score PSI/KS signals. Metrics scope is signed and tenant-filtered; global process
operational counters are separate from private drift statistics. Missing baseline
artifacts fail startup rather than learning from incoming traffic. Insufficient
windows expose readiness, not fabricated zero drift. This adds local monitoring
signals, not a deployed collector or automatic retraining/promotion pipeline.

<!-- ARCH_LATENCY:START -->
| Boundary | Steady p50 / p95 / p99 (ms) | Burst p50 / p95 / p99 (ms) | Target budget |
|---|---|---|---|
| Graph-tabular model-only | 0.8599 / 1.2082 / 1.3811 | 6.0206 / 10.1323 / 17.3515 | Not set |
| Graph-tabular ML HTTP | 24.1856 [23.5904, 25.4889] / 148.8531 [79.5607, 262.7864] / 451.1373 [148.3648, 923.4576] | 211.3241 [189.5522, 246.0480] / 1731.5161 [1686.6238, 1759.2752] / 1764.4703 [1731.2349, 1774.7644] | Not set |
| Graph-tabular Kafka producer-to-SSE | 317.1403 [255.5471, 504.4320] / 1093.6864 [767.5475, 1259.4128] / 1390.3079 [1093.6661, 3112.2117] | 1803.0315 [1798.0925, 2056.2276] / 3122.4876 [2858.3437, 3371.9340] / 3378.6943 [3124.6824, 3380.3191] | Not set |
| GNN probe ML HTTP | 49.2351 [47.0259, 50.7798] / 60.9143 [59.1347, 63.7611] / 65.0856 [60.9234, 67.2485] | 462.1099 [449.1558, 478.9783] / 855.8302 [544.3347, 881.2827] / 923.0505 [856.4557, 926.0234] | Not set |
| GNN probe Kafka producer-to-SSE | 252.6676 [252.2335, 252.9242] / 256.7769 [254.8310, 273.3466] / 504.6816 [256.9020, 514.6331] | 1276.4124 [1274.3241, 1278.1014] / 1536.2107 [1531.2888, 1789.7666] / 1793.6535 [1537.7966, 1796.0234] | Not set |
| Open-loop Graph-tabular ML HTTP | 5/s: 24.3638 [23.9460, 24.8164] / 29.3125 [28.0148, 31.4306] / 31.7146 [29.3098, 36.6051] | 20/s: 25.1776 [24.5084, 25.7342] / 141.6243 [33.6883, 280.1288] / 297.1169 [141.1359, 327.6917] | Not set |
| Open-loop Graph-tabular Scheduled transaction to SSE | 2/s: 246.7673 [225.0377, 271.3212] / 356.7319 [343.3174, 364.1877] / 369.3405 [356.6714, 384.9030] | 8/s: 243.3149 [224.3378, 261.0860] / 367.0305 [345.7877, 394.8842] / 400.4206 [366.4215, 403.4958] | Not set |
| Open-loop GNN probe ML HTTP | 5/s: 23.8960 [23.0663, 25.2640] / 32.6551 [31.0274, 34.3158] / 36.6307 [32.6564, 49.7803] | 20/s: 25.1076 [24.2317, 26.2196] / 236.4433 [45.5337, 327.8940] / 337.7854 [234.6956, 416.4432] | Not set |
| Open-loop GNN probe Scheduled transaction to SSE | 2/s: 264.0472 [240.7202, 287.4180] / 366.3076 [352.8488, 382.2403] / 392.5616 [366.1280, 460.4910] | 8/s: 248.6077 [216.8651, 268.1085] / 362.6406 [342.0090, 371.0681] / 371.9725 [362.4764, 376.1032] | Not set |
| Kafka queue alone | Not measured | Not measured | Not set |
| Feature fetch alone | Not measured | Not measured | Not set |
| Policy/persistence alone | Not measured | Not measured | Not set |
| SSE delivery alone | Not measured | Not measured | Not set |
| GNN worker request (3-hop ego inference only) | 1.3450 / 1.6514 / 1.8903 | 10.2211 / 12.8337 / 13.5027 | Not set |
<!-- ARCH_LATENCY:END -->

## Observed Baseline: Historical Audit

Baseline: `85b10e6e5df87f6ce7f44bb2ea6e12e66d65cf8a`. This diagram describes
existing code, not an assertion of successful deployment or production readiness.

```mermaid
flowchart LR
  UI[React / Vite] -->|REST intake, cases, actions| API[Spring Boot]
  UI -->|notifications SSE: query JWT| API
  UI -->|synthetic SSE and demo REST| ML[FastAPI]
  Producer[Java SimulatorProducer] -->|mule-events| Kafka[Kafka + Zookeeper]
  Kafka -->|mule-events: Java consumer| API
  Kafka -.->|upi.transactions: separate Python process| PyConsumer[kafka_consumer.py]
  PyConsumer -->|rolling feature hashes / sorted sets| Redis[(Redis)]
  PyConsumer -->|prediction REST / backend REST| ML
  API -->|RestTemplate /api/analyze| ML
  ML -->|heterogeneous graph + feature extraction| Graph[Global NetworkX graph]
  Graph --> Fast[Pickled tree + scaler]
  Graph --> Deep[NumPy neighbor aggregator]
  Graph --> Anomaly[Pickled IsolationForest]
  ML -->|read current feature hash| Redis
  ML -->|optional replication| Neo4j[(Neo4j)]
  ML -->|local watchlist lookup| API
  Fast --> Fusion[Heuristic fusion / fixed sigmoid]
  Deep --> Fusion
  Anomaly --> Fusion
  Fusion -->|ranking / recommendations| API
  API --> Policy[PolicyEngine]
  Policy --> PG[(PostgreSQL / Flyway)]
  API -->|global authorized SSE broadcast| UI
  Keycloak[Optional Keycloak OIDC] -.-> API
  ML -->|retrain task + user token| Celery[Celery worker]
  Celery -->|broker and results| Redis
  Celery -->|feedback cases| API
  Celery -->|in-place model updates| Fast
```

## Modules and Entrypoints

| Module | Entrypoint | State / observations |
|---|---|---|
| Backend | `backend/.../ApiApplication.java`, Maven / Spring Boot | Intake, cases, actions, thresholds, SSE, local auth or optional OIDC |
| ML | `ml_service/main.py`, Uvicorn | Imports stateful graph, lazily loads unsafe legacy models; token presence is not validation |
| Graph | `graph_builder.py`, `graph_analytics.py`, `recovery_engine.py` | Global DiGraph and transaction list, optional Neo4j, no bounded adjacency retrieval |
| Python stream worker | `ml_service/kafka_consumer.py` | Separate process; subscribes to upi.transactions, unlike Java consumer |
| Retraining worker | `celery -A celery_app.celery worker` | Redis broker/result store; user-token forwarding; active model mutation |
| Training | `training/train_and_test.py`, `train.py`, notebook | Legacy paths remain separate from the current reproducible AMLworld research evaluator |
| Evaluation | `ml_service/eval/amlworld_full.py`, `ml_service/eval/amlworld_gnn.py`, `scripts/reproduce.py` | Generated full-network USD temporal flow and GNN reports; entity-disjoint split remains not estimable |
| Frontend | `frontend/src/main.jsx`, `App.jsx` | Local token storage; Common.jsx configures backend/ML origins separately |
| Orchestration | `docker-compose.yml`, `run_all.bat`, `render.yaml` | Postgres, Redis, Zookeeper/Kafka, Neo4j, Keycloak, backend, ML, Celery, frontend |
| Existing CI | `.github/workflows/python-package-conda.yml` | Conda dependency ranges, flake8 and broad pytest only |

## HTTP and SSE Inventory

Spring controller prefixes and method mappings are authoritative, not README:

- `/api/auth/login`; `/api/health`, `/api/readiness`.
- `POST /api/intake`, `POST /api/prediction`, `POST /api/demo/seed`.
- `/api/cases`: list/detail, `/{caseId}/actions`, `/{caseId}/status`,
  `/{caseId}/assign`, `/{caseId}/comments`, `/feedback`, `/export/csv`,
  `/stats/summary`, `/policy/thresholds` (the latter are under cases).
- `/api/external/watchlist`, `/watchlist/all`, `/watchlist/add`, `/watchlist/remove/{id}`.
- `/api/audit-logs`, `/api/audit-logs/export/csv`, `/api/users`, `/api/users/{username}/status`.
- Spring SSE: `/api/notifications/subscribe` and `/api/stream/subscribe`; controller
  role guards exist but subscriber storage has no tenant/assignment scope.
- ML: `/`, `/api/health`, `/api/models`, `/api/analyze`, `/api/predict`,
  `/api/batch-predict`, `/api/external-check`, `/api/graph/query`,
  `/api/governance/retrain`, `/api/stream/next`, `/api/stream/subscribe`.
- ML demos: `/api/v1/detect`, `/api/v1/detect/advanced`, `/api/v1/metrics`,
  `/api/v1/audit/{run_id}`, `/api/v1/failure-demo`. These generate graphs rather
  than evaluate persisted real decisions. The advanced ensemble omits graph edges.

## Persistence and Model Loads

Flyway migrations under `backend/src/main/resources/db/migration/` are the running
schema authority; `database/schema.sql` is a separate, drifting schema document.
Tables include accounts, transactions, devices, locations, predictions, alerts,
cases, investigators, audit_logs, threat_intelligence, policy_configurations,
case_comments, complaints and investigator_actions. The initial transaction
schema has NOT NULL sender/receiver foreign keys with ON DELETE SET NULL; deletion
semantics need integration coverage. Monetary types differ between the schema
document and Flyway. There is no tenant key, policy-version ledger, feedback
quality table, transactional outbox, audit hash chain or model manifest in the
observed migrations. Model response JSON is retained on cases.

`ml_models.py` loads `trained_models/fast_path_model.pkl`,
`fast_path_scaler.pkl`, `gnn_weights.pkl`, `isolation_forest.pkl`. Absent artifacts
trigger synthetic training; some load failures also retrain. They are not verified
against hashes or a feature schema. Training writes the same locations. The
offline GNN trainer is a different forward pass from the serving implementation.

`GLOBAL_GRAPH`, `GLOBAL_TXNS`, and complaint uplifts live in a Python process.
Graph edges overwrite repeated sender/receiver pairs. Redis stores rolling
aggregates, not the specified bounded, versioned adjacency cache. Neo4j replication
is best effort, not the authoritative serving source. Multiple Uvicorn workers
would not share Python state or the in-memory AUDIT_RUNS map.

## Latency Budget and Measurement Status

The preceding generated table separates the selected graph-tabular service from
the isolated [GNN network probe](../reports/latency-pipeline-gnn.json). The
probe uses the same service implementation with a verified simulator bundle,
not the AMLworld research models. This table records the historical
audit's missing stage-by-stage measurements; its dashes are deliberately not
zero and are not current replacements for the generated table above.
Deployment-scale capacity remains unmeasured. Budgets/SLOs have not
been set; legacy batch duration divided by rows is not a request-latency
measurement.

| Stage | Target Budget | Single-Row p50 | p95 | p99 | Steady/Burst Evidence |
|---|---|---|---|---|---|
| Kafka queue / consume | Not set | - | - | - | Not measured |
| Feature / adjacency fetch | Not set | - | - | - | Not measured |
| Fast-path model | Not set | - | - | - | Not measured |
| Deep-path graph / inference | Not set | - | - | - | Not measured |
| Fusion / policy / persistence | Not set | - | - | - | Not measured |
| SSE delivery | Not set | - | - | - | Not measured |
| ML HTTP | Not set | - | - | - | Not measured |
| Kafka-to-SSE total | Not set | - | - | - | Not measured |
