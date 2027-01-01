# MuleNet

MuleNet is a research platform for evaluating graph-based money-mule detection
and investigator review workflows. It combines Spring Boot, FastAPI, React,
Kafka, Postgres, Redis and optional Keycloak OIDC. Current evidence comes from
simulated datasets, not bank deployments. The project is under active hardening
and is **not approved for production decisions**.

## Current Status

Shared as-of features, future-only labels, real message-passing models, verified
model bundles and an authenticated, audited backend are implemented and tested.
The replacement investigator console uses the authenticated platform API, with
no substitute decision data. Local desktop and mobile browser workflows pass
against the Testcontainers stack with both explicit demo authentication and
[real Keycloak PKCE through the built Nginx image](reports/frontend-oidc.json).
These use synthetic transactions and ephemeral test users, not a production
identity deployment. The existing local Compose installation now passes a
[data-preserving upgrade check](reports/runs/phase6-local-upgrade/after.json) and
[actual browser login and late-arrival smoke](reports/runs/phase6-local-upgrade/live-browser.json).
The [ordering fix](docs/AUDIT.md#current-source-remediation) is deployed there:
observed-prefix snapshots and earlier decisions remain immutable. This is a
loopback research installation, not global upstream completeness or a public
fraud-backend deployment. The earlier same-timestamp smoke remains historical.
The recorded [synthetic clean-checkout Make chain](reports/clean-checkout.json)
passes with fresh candidates and an automatically built, source-verified ML
image; inherited test-model/image overrides are rejected. Host toolchains and
vendor caches are prerequisites, not a pristine-machine certification.
Hosted [Verification](https://github.com/anmoliot/MuleNet/actions/runs/52988119524)
and [Security](https://github.com/anmoliot/MuleNet/actions/runs/52988119797)
passed for checkpoint `752ee48`; later source changes require their own checks.
AMLworld entity generalization, broader topology ablations and deployment-scale load
testing remain unfinished. Local measured boundaries are
detailed below. The
[completion checklist](docs/DOD_CHECKLIST.md) is authoritative.

The [historical local security aggregation](reports/security-gate.json) retains
its original input digests. Root reports have since been refreshed, so its old
passed flag must not certify the current working tree or be confused with the
hosted checkpoint above. Neither is production approval. The public Spring upgrade passes local
stack/browser and backend image/advisory checks. Historical provider-credential rotation is operator-attested, not
independently verified. See
[security exceptions](docs/SECURITY_EXCEPTIONS.md).

The ML service exposes authenticated, tenant-isolated drift signals tied to a
verified training reference. Insufficient windows are explicitly not ready;
drift requests review, never an automatic hold or model promotion. Older bundles
without that reference require the [documented upgrade](docs/RUNBOOK.md).

## Architecture

```mermaid
flowchart LR
  UI["React investigator console: locally verified workflows"] --> API["Spring Boot: OIDC and tenant authorization"]
  API --> K["Kafka: account-keyed ingestion"]
  K --> Ledger["Postgres: deduplication and event ledger"]
  Ledger --> ML["FastAPI: signed internal requests"]
  ML --> Cache["Redis: complete bounded snapshots"]
  ML --> Models["Verified XGBoost and GATv2 candidates"]
  Models --> Policy["Versioned review policy"]
  Policy --> Outbox["Postgres: decisions, audit chain and outbox"]
  Outbox --> SSE["Authenticated tenant-scoped SSE"]
  SSE --> UI
```

SOFT_HOLD is a time-limited internal review state, not a bank-account freeze.
See [platform contracts](docs/PLATFORM_CONTRACT.md) and the
[baseline architecture audit](docs/ARCHITECTURE.md).

## Development

Use the Python version in `.python-version` and dependencies in `uv.lock`.
Install uv, Node/npm, Java/Maven and Docker first. Do not deploy placeholder
secrets or expose the ML service.

```sh
uv sync --frozen --all-groups
uv run --frozen --all-groups python scripts/bootstrap_secrets.py
uv run --frozen --all-groups python scripts/record_tests.py --phase local
uv run --frozen --all-groups python scripts/eval_smoke.py --allow-synthetic
```

The smoke check trains fresh seeded models and compares generated results against
reviewed golden evidence. It is a regression check, not a banking-effectiveness
claim. Fresh comparisons pass on reviewed Windows and Linux runtime references;
cross-platform numerical equivalence is not claimed. Read [data licensing](data/README.md), [security setup](docs/SECURITY_SETUP.md)
and [the runbook](docs/RUNBOOK.md) before starting services.

### Local Simulated Demo

With GNU Make, uv, Node/npm and Docker installed, use a private user-owned
checkout:

```sh
make RUN_ID=research-demo demo
make RUN_ID=research-demo demo-down
```

The dedicated target explicitly opts into simulation, trains and evaluates its
own candidate, builds isolated images and requires healthy authenticated
Kafka-to-ML-to-SSE decisions. The [recorded first-start receipt](reports/runs/demo-local-20261219-v4/demo-first-up.json)
passes that local check. Use the printed loopback URL and the generated private
credentials file; no default password is provided. Shutdown preserves the
demo database volume and does not target an existing installation. Read the
[demo prerequisites and browser verification](docs/RUNBOOK.md#isolated-simulated-demo),
including Windows directory permissions. This is not pristine-machine,
production-security, public-backend or bank-effectiveness acceptance.

## Evaluation

Tables are generated by `scripts/render_readme_metrics.py`; do not edit values.
Thresholds are selected on validation only. Report files retain the full protocol.

<!-- METRICS:START -->
All datasets below are simulated. Values include 95% confidence intervals.

| Dataset | Split | Model | Test rows | VAL threshold | ROC-AUC | PR-AUC | Recall @ FPR<=0.1% | Precision @ top-50 | Alerts/day | ECE |
|---|---|---|---:|---:|---|---|---|---|---|---|
| Local simulator | temporal | tabular_graph | 180 | 0.2500 | 0.8020 [0.7093, 0.9034] | 0.1360 [0.0763, 0.3194] | 0.0000 [0.0000, 0.0000] | 0.1020 [0.0735, 0.1356] | 0.0000 [0.0000, 0.0000] | 0.0466 [0.0414, 0.0732] |
| Local simulator | entity | tabular_graph | 340 | 0.2857 | 0.5423 [0.4493, 0.6292] | 0.0924 [0.0644, 0.1915] | 0.0000 [0.0000, 0.0000] | 0.0952 [0.0586, 0.1443] | 0.0000 [0.0000, 0.0000] | 0.0386 [0.0349, 0.0482] |
| PaySim (pre-transfer) | temporal | XGBoost | 130116 | 0.5000 | 0.9978 [0.9974, 0.9981] | 0.8952 [0.8837, 0.9061] | 0.7392 [0.6004, 0.7596] | 1.0000 [1.0000, 1.0000] | 221.3154 [214.8685, 228.0846] | 0.0013 [0.0011, 0.0015] |
| AMLworld HI-Small (USD) | fixed temporal | XGBoost flow baseline | 394364 | 0.4286 | 0.7264 [0.5961, 0.8567] | 0.1764 [0.0375, 0.4011] | 0.2778 [0.1111, 0.5000] | 0.1054 [0.0435, 0.1832] | 4.0000 [1.5000, 6.5000] | 0.0001 [0.0001, 0.0001] |
| AMLworld LI-Small (USD) | fixed temporal | XGBoost flow baseline | 534676 | 0.0222 | 0.8126 [0.6457, 0.9237] | 0.0004 [0.0001, 0.0019] | 0.0000 [0.0000, 0.0000] | 0.0013 [0.0000, 0.0041] | 0.0000 [0.0000, 0.0000] | 0.0001 [0.0001, 0.0001] |
| AMLworld HI-Small (USD) | fixed temporal | Edge-aware GATv2 GNN | 394364 | 0.0526 | 0.5870 [0.5044, 0.6696] | 0.0066 [0.0000, 0.0339] | 0.1667 [0.0000, 0.3333] | 0.0400 [0.0000, 0.1000] | 61.0000 [50.5000, 71.5000] | 0.0002 [0.0002, 0.0002] |
| AMLworld LI-Small (USD) | fixed temporal | Edge-aware GATv2 GNN | 534676 | 0.0043 | 0.7655 [0.6222, 0.8884] | 0.0097 [0.0001, 0.0643] | 0.1429 [0.0000, 0.3571] | 0.0400 [0.0000, 0.1000] | 12.0000 [7.0000, 16.5000] | 0.0001 [0.0001, 0.0001] |

Simulator operating point: VAL only; maximize recall at empirical FPR <= 0.001.
The displayed threshold is rounded; serving uses the full-precision artifact value.

AMLworld entity split: positive account/as-of rows on the fixed whole-component assignment (USD labels).

| Network | Train positives | VAL positives | Test positives | Test rows | Positive components | Supported partitions (upper bound) | Performance |
|---|---:|---:|---:|---:|---:|---:|---|
| [HI-Small](reports/metrics-amlworld-HI-Small-entity.json) | 2367 | 1 | 0 | 171588 | 3 | 2 | Not estimable |
| [LI-Small](reports/metrics-amlworld-LI-Small-entity.json) | 2004 | 1 | 0 | 227590 | 5 | 3 | Not estimable |

The bound counts components with multiple positive rows plus pairs of single-positive components. It ignores negative-class and partition-size requirements. No seed or threshold was retuned.
<!-- METRICS:END -->

PaySim is simulated transaction classification, not topology validation. Its
post-transfer diagnostic is not deployable pre-transfer evidence. The account
simulator forecasts a different outcome and cannot be directly ranked against
PaySim. AMLworld rows include a first-order XGBoost flow baseline and a
two-layer edge-aware GATv2 evaluation on every account in the fixed temporal
split. Each graph contains every USD edge in its as-of window; NeighborLoader
limits message-passing neighborhoods, and sampled training seeds are disclosed
in the generated reports. HI-Small does not show a low-FPR GNN test improvement
over the flow baseline. LI-Small's GNN point estimate is higher, but the sparse
test positives leave broad uncertainty. The generated comparison retains the
flow fallback unless both validation and untouched test improve. AMLworld is
simulated data with sparse daily snapshots, no independent cash-out ledger, and
no per-typology labels. These runs do not measure time-to-detect, end-to-end
GNN serving latency, or production effectiveness. The entity-disjoint split remains
not estimable. HI-Small cannot meet the positive-row minimum under any
whole-component assignment for these snapshots. LI-Small is not ruled out by
that bound, but its fixed test partition still has no positives. No alternative
assignment was selected after inspecting labels.

Intervals use a row bootstrap, ignoring account/ring dependence; additional
exact binomial bounds expose degenerate operating-point uncertainty. The GNN
did not earn the default path on the recorded simulator validation runs.
XGBoost with graph features remains the default for the simulator benchmark.
The AMLworld flow and GNN evaluations are research-only and neither changes the
serving model. No real financial benefit has been measured.

## Latency

<!-- LATENCY:START -->
Model-only, single-request wall-clock timings in milliseconds.

| Load | Requests | Concurrency | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|
| steady | 200 | 1 | 0.8599 | 1.2082 | 1.3811 |
| burst | 200 | 8 | 6.0206 | 10.1323 | 17.3515 |

GNN online worker; one request scores the target in its 3-hop ego graph. Successful request timings include process IPC and deadline checks; rejected attempts are reported separately.

| Load | Requests | Concurrency | Successful | Rejected | Reject rate | Successful p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GNN worker steady | 200 | 1 | 200 | 0 | 0.0000% | 1.3450 | 1.6514 | 1.8903 |
| GNN worker burst | 200 | 8 | 200 | 0 | 0.0000% | 10.2211 | 12.8337 | 13.5027 |
Synthetic local fixture only; a single-host worker-capacity probe, not a production SLO or capacity guarantee.
See [GNN worker benchmark](reports/latency-gnn.json) for model/data hashes, individual outcomes and exclusions. This is not the Kafka-to-SSE GNN path.

Actual-network local stack; individual request timings with 95% bootstrap intervals (ms).

| Boundary | Load | Requests | Concurrency | p50 | p95 | p99 |
|---|---|---:|---:|---|---|---|
| Graph-tabular ML HTTP | steady | 100 | 1 | 24.1856 [23.5904, 25.4889] | 148.8531 [79.5607, 262.7864] | 451.1373 [148.3648, 923.4576] |
| Graph-tabular ML HTTP | burst | 100 | 8 | 211.3241 [189.5522, 246.0480] | 1731.5161 [1686.6238, 1759.2752] | 1764.4703 [1731.2349, 1774.7644] |
| Graph-tabular Kafka producer-to-SSE | steady | 100 | 1 | 317.1403 [255.5471, 504.4320] | 1093.6864 [767.5475, 1259.4128] | 1390.3079 [1093.6661, 3112.2117] |
| Graph-tabular Kafka producer-to-SSE | burst | 100 | 8 | 1803.0315 [1798.0925, 2056.2276] | 3122.4876 [2858.3437, 3371.9340] | 3378.6943 [3124.6824, 3380.3191] |
| GNN probe ML HTTP | steady | 100 | 1 | 49.2351 [47.0259, 50.7798] | 60.9143 [59.1347, 63.7611] | 65.0856 [60.9234, 67.2485] |
| GNN probe ML HTTP | burst | 100 | 8 | 462.1099 [449.1558, 478.9783] | 855.8302 [544.3347, 881.2827] | 923.0505 [856.4557, 926.0234] |
| GNN probe Kafka producer-to-SSE | steady | 100 | 1 | 252.6676 [252.2335, 252.9242] | 256.7769 [254.8310, 273.3466] | 504.6816 [256.9020, 514.6331] |
| GNN probe Kafka producer-to-SSE | burst | 100 | 8 | 1276.4124 [1274.3241, 1278.1014] | 1536.2107 [1531.2888, 1789.7666] | 1793.6535 [1537.7966, 1796.0234] |

Synthetic hot-account traffic on a local stack, not a production SLO. Graph-tabular is the selected simulator path.
Kafka timing starts before producer send and ends after receipt of both committed decisions over HTTP SSE; ingestion REST/outbox is excluded.
See [raw network benchmark](reports/latency-pipeline.json) for identities, sample timings, precise boundaries and limitations.
The [GNN network probe](reports/latency-pipeline-gnn.json) explicitly selects the neural path in an isolated test container. Separate runs are not a controlled latency comparison or a model promotion.

**Open-loop local measurements** (ms, 95% request-bootstrap intervals).
Each timer starts at its planned arrival, including late client dispatch. Kafka timing also includes transaction preparation.
These short synthetic waves do not establish sustainable throughput or production capacity.

| Boundary | Load | Requests | Offered/s | p50 | p95 | p99 |
|---|---|---:|---:|---|---|---|
| Open-loop Graph-tabular ML HTTP | steady | 100 | 5 | 24.3638 [23.9460, 24.8164] | 29.3125 [28.0148, 31.4306] | 31.7146 [29.3098, 36.6051] |
| Open-loop Graph-tabular ML HTTP | burst | 100 | 20 | 25.1776 [24.5084, 25.7342] | 141.6243 [33.6883, 280.1288] | 297.1169 [141.1359, 327.6917] |
| Open-loop Graph-tabular Scheduled transaction to SSE | steady | 100 | 2 | 246.7673 [225.0377, 271.3212] | 356.7319 [343.3174, 364.1877] | 369.3405 [356.6714, 384.9030] |
| Open-loop Graph-tabular Scheduled transaction to SSE | burst | 100 | 8 | 243.3149 [224.3378, 261.0860] | 367.0305 [345.7877, 394.8842] | 400.4206 [366.4215, 403.4958] |
| Open-loop GNN probe ML HTTP | steady | 100 | 5 | 23.8960 [23.0663, 25.2640] | 32.6551 [31.0274, 34.3158] | 36.6307 [32.6564, 49.7803] |
| Open-loop GNN probe ML HTTP | burst | 100 | 20 | 25.1076 [24.2317, 26.2196] | 236.4433 [45.5337, 327.8940] | 337.7854 [234.6956, 416.4432] |
| Open-loop GNN probe Scheduled transaction to SSE | steady | 100 | 2 | 264.0472 [240.7202, 287.4180] | 366.3076 [352.8488, 382.2403] | 392.5616 [366.1280, 460.4910] |
| Open-loop GNN probe Scheduled transaction to SSE | burst | 100 | 8 | 248.6077 [216.8651, 268.1085] | 362.6406 [342.0090, 371.0681] | 371.9725 [362.4764, 376.1032] |

Arrival ledgers: [Graph-tabular](reports/latency-pipeline-open.json), [GNN probe](reports/latency-pipeline-gnn-open.json).
The earlier [GNN run](reports/runs/phase3-open-loop/gnn-concurrency-rejection.json) hit the server concurrency limit. The successful GNN probe uses a rebuilt image without duplicate ensemble scoring. The two model runs are not a controlled comparison.
<!-- LATENCY:END -->

Model-only timings exclude feature extraction, Redis, HTTP, Kafka, policy and
SSE. Any separately reported network benchmark has its own explicit boundaries.
Neither experiment establishes deployment-scale latency or throughput guarantees.
The model-only and network experiments use different bundles and payloads;
their JSON reports record the identities. Do not compare them as the same workload.

## Simulated Versus Implemented

| Surface | Status |
|---|---|
| PaySim, AMLworld and local typology generator | Simulated data |
| I4C/NCRP watchlist | Simulated I4C/NCRP-style adapter; no government access |
| Bank freeze or victim recovery | Not implemented or measured |
| Models | Actual XGBoost, Isolation Forest and PyG message passing |
| Kafka, persistence, cache and authenticated scoring | Actual local integration tests |
| STR export | Draft/template evidence JSON, not a regulatory filing |
| Artifacts | Hash/schema checked; publisher attestation absent |
| Frontend | Legacy view awaiting API and workflow migration |

## Documentation

- [Evidence audit](docs/AUDIT.md), [decisions](docs/DECISIONS.md), [execution log](docs/CHANGELOG_AGENT.md)
- [Model card](docs/MODEL_CARD.md), [feature contract](docs/FEATURE_CONTRACT.md), [runbook](docs/RUNBOOK.md)
- [Threat model](docs/THREAT_MODEL.md), [privacy](docs/PRIVACY.md), [security exceptions](docs/SECURITY_EXCEPTIONS.md)

Roadmap: primary topology evaluation, deployment-scale load measurements, observability
and hosted CI, production identity deployment, independently reviewed deployment
security. Historical pitch documents and unsafe launchers have been retired.

## License

Project code is [MIT licensed](LICENSE), with NoString affiliation. Benchmarks
have separate supplier terms; raw datasets are not committed here.
