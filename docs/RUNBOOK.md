# Research Runbook

## Installation Boundary

This is not a production deployment guide. Read SECURITY_SETUP.md and
SECURITY_EXCEPTIONS.md first. Resolve credentials and vendor findings before
considering live deployment. Never use real customer data in this installation.
The retired Render file and Windows launcher must not be reused.

Use the locked environment and generated per-install secrets. Bootstrap preserves
existing secrets unless its documented upgrade mode is explicitly selected.
Restrict .env permissions; never paste its contents into logs or issues.

## Verify

### Isolated Simulated Demo

Use Linux or WSL with GNU Make, uv, Node/npm and a running Docker daemon. The
first run needs access to the pinned dependency and image registries. Start a
separate research installation, never an existing database with new secrets:
Use a private, user-owned checkout; on Windows protect the demo directory before
generating secrets, rather than relying on inherited shared-folder permissions.

```sh
make RUN_ID=research-demo demo
make RUN_ID=research-demo DEMO_BROWSER=1 demo-verify
make RUN_ID=research-demo demo-down
```

The dedicated `demo` target explicitly passes `--allow-synthetic`, trains and
evaluates a fresh seeded candidate, verifies its manifest and builds separate
application images. It does not download AMLworld or replace primary evaluation.
The optional browser check requires the pinned Playwright Chromium installation
(`cd frontend && npx playwright install --with-deps chromium`). Normal startup
still requires real authenticated seed-to-Kafka-to-ML-to-SSE decisions; mocks or
degraded scoring cannot satisfy it. A failed stage remains a failure.

Use the loopback website URL printed by the command. Only its frontend port is
published; the backend, ML service, Kafka, Redis and database stay internal.
The demo uses the explicitly enabled demo authentication profile, not Keycloak.
Its generated username is `admin`; read `MULENET_DEMO_ADMIN_PASSWORD` privately
from `.tools/demo/research-demo/private.env`. No default password is supplied or
printed. Never publish that file or use it with real customer data.
POSIX files must have owner-only permissions. For WSL checkouts on a Windows
drive, Windows PowerShell must be on `PATH`: startup automatically applies and
verifies an owner-and-SYSTEM-only DACL with the narrowly scoped helper. It
refuses missing permission tooling or reparse-point paths rather than trusting
`chmod` on a Windows-backed file. Ownership and system audit ACLs are unchanged.

Each bounded lowercase run identifier owns separate project-prefixed containers,
networks, volume, registry and credentials. Reports go to
`reports/runs/demo-research-demo/`. Repeating startup reuses the verified state
without resetting keys or weights. Changed source/configuration/model bytes or
partial provisioning require a new run identifier, not automatic repair or
fallback. `DEMO_PORT` selects an unoccupied loopback port explicitly;
`DEMO_EPOCHS` must match the original run. Shutdown only targets that owned
project, preserves its database volume and never invokes `down -v`.

This is a local synthetic usability workflow, not public deployment, bank
effectiveness, real watchlist access or production authorization. The existing
OIDC installation is a different project and must not be reconfigured to make
this check pass. On Windows, independently check the selected browser URL: a
free WSL port does not certify that an unrelated Windows application is absent.

### Unit and Regression Checks

```sh
uv sync --frozen --all-groups
uv run --frozen --all-groups python scripts/record_tests.py --phase local
uv run --frozen --all-groups python scripts/eval_smoke.py --allow-synthetic
uv run --frozen --all-groups python scripts/check_unsafe_paths.py
uv run --frozen --all-groups python scripts/render_readme_metrics.py --check
```

The Java test recorder requires Docker, Maven, Java and the locally built ML
image. Use --wsl only on Windows with the documented WSL toolchain. Mocked unit
tests do not establish running full-stack acceptance.

The current clean-checkout receipt starts from clean source and a fresh Python
environment, trains its own candidates and automatically builds/source-verifies
its run-specific ML image. The earlier receipt, retained in Git history, reused
a prebuilt image and an explicit test-bundle override; that narrower historical
result must not be used to certify provisioning. Neither run certifies a
pristine OS or production deployment.

### Fresh-Checkout Provisioning Check

GNU Make, Docker, uv, Node/npm and Java/Maven are host prerequisites. Use a
fresh clone and a new run identifier; do not export a test-model or test-image
override. The stdlib-only recorder invokes the complete literal Make chain:

```sh
python scripts/accept_clean_checkout.py --dataset sim --allow-synthetic --run-id clean-review --epochs 2
```

This is a short synthetic reproduction check, not primary-benchmark performance.
Make now selects the account bundle trained under the same run identifier and
builds a dedicated ML image before benchmark/Java acceptance. Its image verifier
checks actual copied source, OS inventory and runtime restrictions. The recorder
refuses a pre-existing candidate/image or inherited provisioning overrides and
binds the resulting image smoke and model manifest into its report. Vendor
download/BuildKit caches may still be reused; this does not claim a pristine OS
or independent production environment. Never substitute this command for an
AMLworld evaluation or convert a failed run into a passing receipt.

### Existing Local Website Probe

For an already configured loopback OIDC installation, check the investigator
console and its actual same-origin API without reading credentials or seeding
transactions:

```sh
python scripts/record_live_services.py --wsl --base-url http://localhost:3000
```

Omit `--wsl` when Docker runs natively. This does not provision a stack or create
users. It requires all declared services, successful schema migration, loopback
bindings, the real console, JSON health/auth APIs, matching OIDC discovery and
rejection of an unauthenticated alert request. It refuses redirects and HTML
responses masquerading as API success; a failed probe writes a failed receipt.
It does not verify model/image freshness, authenticated browser workflows or
production readiness. Use existing operator-managed Keycloak accounts, not
default credentials. If Windows port 8080 belongs to another application, use
the frontend's `/api` proxy on port 3000; do not terminate the unrelated process.

### Observation-Order Upgrade

The observation-order migration is additive and must run through the privileged
migration path before starting the updated backend. It preserves event payloads
and existing decisions; legacy ledger rows are assigned the explicit baseline
sequence zero, not a fabricated processing order. New insertions receive a
tenant-local sequence transactionally, including when an older writer omits the
new column. The runtime role loses ledger UPDATE/DELETE rights; any future
authorized retention/erasure job must use a separate audited operational path.

New decisions include their observed-prefix cutoff, event-time frontier and a
late-arrival reason when applicable. Replay context by tenant, `as_of` and
`context_observation_sequence`, not event time alone. Do not rewrite old decisions
or guess a cutoff for decisions created before the upgrade. Previously dead-lettered
valid events are not automatically resubmitted: use the existing admin-only replay
operation with an audited rationale after investigating the original failure.
The dedicated local upgrade/ordering tests do not certify an existing installation
has been migrated, a new backend image scanned or a public service deployed.

### Observe an Existing Local Upgrade

`scripts/record_installation_upgrade.py` observes the exact `mulenet` research
project on native Linux/WSL. It does not read credentials, mutate records, apply
migrations, rebuild images or restart services. It refuses non-loopback bindings,
missing/unhealthy services and tenants other than the local research tenant.
Use a quiet maintenance window, a private database backup and the same reviewed
Compose files/volumes as the existing installation. Never use `down -v` or delete
the identity volume to make a migration pass.

```sh
python scripts/record_installation_upgrade.py --out reports/runs/local-upgrade/before.json
# Apply the reviewed migration with the privileged migrate service, then start
# only the application services using the explicitly built image tags.
python scripts/record_installation_upgrade.py --baseline reports/runs/local-upgrade/before.json --out reports/runs/local-upgrade/after.json
```

The after check requires preserved ledger and immutable decision data, the old
audit prefix, persistent service identities/mounts and the expected installed
schema. Review-only decision fields can legitimately change and are excluded.
Historical rows remain the explicit unsequenced baseline. Running application
image IDs must match selected built tags, with a changed backend image; tag
equality alone is not signed build provenance or a vulnerability scan. The
probe records failure rather than substituting older observations. Retain both
receipts and the original command logs. A readable backup archive is not an
independently restored backup or a disaster-recovery acceptance test.

For the configured local website only, the separately opt-in browser probe uses
the existing local research administrator and generated password from `.env`:

```sh
node frontend/scripts/verify-local-installation.mjs --allow-synthetic --username admin --out reports/runs/local-upgrade/live-browser.json
```

The username is an explicit selection of an already configured local identity,
not a shipped login or permission to create a default user. The probe refuses
missing credentials and does not provision/reset users or print secrets. Set
`MULENET_BROWSER_FRONTEND_DIR` to the prepared Linux browser dependency directory
when needed. It validates the actual served source manifest/CSP, normal PKCE
login, healthy synthetic scoring, late-event causal evidence, unchanged earlier
results, duplicate API submission, authenticated SSE, disabled demo seeding,
desktop/mobile display and logout. It does not certify real cross-partition
delivery, production identity controls or public-internet deployment. Synthetic
probe transactions and their audit records deliberately remain in this research
installation. Screenshots are kept only in the ignored local tools directory.

### Bounded Windows Preview Keeper

For an already configured local stack, PowerShell 7 can keep WSL awake outside
the agent's short-lived command job. This is an on-demand Task Scheduler job
under the current Windows user with Limited run level, a hidden window and no
logon trigger. Its lifetime is bounded, not an automatic startup service or
public deployment. No passwords are stored in the task. It does not provision
Docker, start a missing stack, change port bindings or alter application data.

```powershell
./scripts/start_local_preview.ps1 -Out reports/runs/local-preview/preview-keeper.json
./scripts/verify_preview_idle.ps1 -KeeperReceipt reports/runs/local-preview/preview-keeper.json -Out reports/runs/local-preview/preview-idle.json
python scripts/record_live_services.py --wsl --out reports/runs/local-preview/availability.json
```

An existing task is never overwritten; a differently managed task at the selected
name is refused. The idle verifier checks the registered task and unchanged WSL
boot instance across its observation interval without Linux calls in between.
The separate HTTP probe is still required. Neither proves availability through
host sleep, logout, power loss or every future request. To remove only the managed
keeper, without stopping the applications or removing their volumes:

```powershell
./scripts/start_local_preview.ps1 -Stop -Out reports/runs/local-preview/keeper-stopped.json
```

### Retraining References

The smoke comparison selects the reviewed operating-system/architecture reference
and checks exact Python/package versions and LF-normalized recipe hashes. All
metrics, including calibration, use the same strict tolerance recorded in the
generated report. There is no legacy or cross-platform fallback. Collection never
counts as a passed comparison. The legacy Windows reference and differences
remain available for diagnosis; this does not establish cross-platform numerical
equivalence or effectiveness on real transactions.

After reviewing a deliberate recipe/runtime change, collect independent fresh
executions on each supported platform (use distinct report paths), then review
the unchanged-source receipts and generated reference in the code review:

```sh
uv run --frozen --all-groups python scripts/eval_smoke.py --allow-synthetic --record-only --out reports/runs/reference-a.json
uv run --frozen --all-groups python scripts/eval_smoke.py --allow-synthetic --record-only --out reports/runs/reference-b.json
uv run --frozen --all-groups python scripts/record_smoke_golden.py reports/runs/reference-a.json reports/runs/reference-b.json
uv run --frozen --all-groups python scripts/eval_smoke.py --allow-synthetic
```

Existing references are never overwritten implicitly. Reviewed replacements
require `--replace-reviewed-reference`. Both input receipts must remain committed
under `reports/runs`; their exact hashes, distinct execution identifiers, runtime,
recipe and bit-identical measurements are verified before every comparison.
Do not regenerate references just to accept an unexplained regression. CI uses
comparison only; it does not collect or update references.

### ML Runtime Verification

The ML Dockerfile installs public, signed Wolfi packages into an empty root in
a builder stage. The final image contains that root, the locked Python wheels
and application source, not the Debian/Alpine builders or their tooling. The
signing key's pinned fingerprint and package signatures must verify; missing
versions fail the build. No private image repository is required. This is a
project-built runtime, not a commercial support or production-security claim.

```sh
docker build -f ml_service/Dockerfile -t mulenet/ml:local .
python scripts/verify_ml_image.py
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD/reports:/reports" -v mulenet-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --timeout 30m --format cyclonedx --output /reports/sbom-ml-image.json mulenet/ml:local
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD/reports:/reports" -v mulenet-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --timeout 30m --scanners vuln --format json --output /reports/trivy-ml.json --exit-code 1 mulenet/ml:local
```

Use the locked host Python runtime for the recorder; on Windows pass `--wsl`
to access Docker in WSL. The recorder checks the actual container's unprivileged
identity, read-only application root, dropped capabilities, no-new-privileges,
network isolation, absent shell/package tools, imports, installed OS pins and
copied source hashes. Its generated receipt is not an HTTP or model benchmark;
run the full Java integration/browser suite separately with the same image.

OS package maintenance is deliberate: build an isolated reviewed candidate
against the public signed repository, then record its installed inventory with
`python scripts/verify_ml_image.py --image mulenet/ml:review-candidate --write-runtime-lock --replace-reviewed-lock --out reports/runs/runtime-inventory-review.json`.
This collection mode explicitly reports `pass=false` and cannot satisfy the
security gate. Review the exact package changes, rebuild the primary image with
the generated pins, rerun smoke/integration/scan acceptance, and commit the lock
and receipts together. Do not remove package metadata, ignore advisories or
reuse an older scan after a failed database download.

### Archive-Only Image Scanning

Run on Linux or inside WSL after building the current-source images. The trusted
Docker CLI exports each image; the scanner has no daemon socket or source-tree
mount. Use native-Linux temporary storage. An optional `--cache-dir` must be a
dedicated native-Linux directory, never the Windows-mounted checkout.

```sh
python scripts/scan_image_archive.py --service ml
python scripts/scan_image_archive.py --service backend
python scripts/scan_image_archive.py --service frontend
python scripts/security_gate.py
```

Each command retains raw Trivy JSON, a CycloneDX SBOM and an image-identity
receipt in `reports/`. Docker/OCI metadata and layer digests are verified before
scanning. Missing output, execution failure, changed image identity and any
vulnerability findings fail acceptance. Do not edit reports, exclude severities,
mount the Docker socket into the scanner, or replace a failed run with an older
scan. The aggregate gate also needs current tests and dependency/history scans;
image scans alone do not certify the whole project or its deployment.

### Browser Runtime on Windows/WSL

The actual-stack browser test normally uses Node and Playwright in the same
environment as Maven. A Windows browser reaching a WSL backend is an explicit
local bridge, not a deployed network test. If host policy blocks that bridge,
do not disable the firewall or bypass authenticated APIs. From WSL,
`bash scripts/prepare_linux_browser.sh` prepares the pinned Linux Node release
after checksum verification, installs locked browser dependencies in the ignored
workspace tools directory, and installs Chromium dependencies. Copied source is
hash-compared against the checkout before and after the run; output paths are
linked to the checkout. No alternate API or decision generator is used.

Set MULENET_BROWSER_FRONTEND_DIR to ../.tools/linux-browser/frontend relative to
backend, MULENET_BROWSER_NODE to the absolute prepared Linux node executable,
MULENET_BROWSER_BACKEND_HOST to 127.0.0.1. On Windows forward these explicit
values through WSLENV when running the Java
recorder with --wsl. This is a local tooling recipe, not production setup.

The browser fixture respects the real login throttle and waits only for its
bounded Retry-After before one explicit resubmission; it does not increase the
login allowance. Acceptance requires both complete desktop/mobile release and
auditor flows, no retries by Playwright and no skipped tests. The test records
server-directed cooldown annotations separately from test failures.

### Local Keycloak and Serving-Image Acceptance

The optional OIDC configuration uses exact loopback origins shared by the
environment template, bootstrap, backend CORS and realm callbacks. Vite's dev
origin and the Compose frontend origin are both registered, including their
exact logout callback paths. The OIDC override supplies the browser-visible
issuer origin to Nginx's CSP; do not replace it with a wildcard.

The realm contains no users or default user passwords. Follow SECURITY_SETUP.md
to configure the administrator-only tenant attribute and assign investigator
roles. The UI client uses authorization code with PKCE, not a password grant.
Keep its default basic scope: Keycloak uses this scope to map the access-token
subject. A signed token missing the required identity contract must remain
rejected, not repaired from a display name or username.

Realm import does not update an existing realm on restart. Existing operators
must explicitly review and apply the exact redirect/logout origins, default
client scopes and managed tenant profile using authorized identity administration.
Do not delete the Keycloak volume or replace existing users to apply this change.
The bootstrap also deliberately preserves an existing installation's environment;
review its old origin allowlist explicitly rather than overwriting secrets.

The separate acceptance fixture starts actual Keycloak and the built Nginx image,
with synthetic transactions, generated test-only users and a real backend, Kafka,
Postgres, Redis and ML service. It does not start the Compose deployment or reuse
installation identity data. Build both local images and supply a verified
MULENET_TEST_MODEL_DIR as described above, then run:

```sh
python scripts/record_maven_tests.py --tests OidcBrowserTest,ReviewPolicyTest --out reports/oidc-java-tests.json
```

Use --wsl and the prepared same-VM browser variables on Windows. The isolated
frontend fixture owns loopback port 5182; stop only a known conflicting process
or select a deliberately configured test port rather than killing unrelated
services. The driver verifies the built image's source manifest and CSP, and
requires complete desktop/mobile review, release, policy, auditor, provider-logout
and forged-callback checks without skips or flaky retries. Password grants are
rejected separately. Tokens remain in memory and logs redact fixture credentials.

The normal Nginx upstream remains the fixed internal backend service. Only this
test fixture explicitly enables a restricted Testcontainers host upstream; an
arbitrary external upstream or injected configuration is rejected. The image
runs read-only, non-root and without Linux capabilities. These local checks do
not establish production TLS, external IdP policy, MFA, deployed monitoring or
full Compose startup acceptance. Access-token expiry clears local access; only
explicit sign-out initiates provider logout.

## Models and Rollback

### Drift Reference Upgrade

New serving bundles require drift-reference.json, included in the manifest hash
checks. Missing, tampered or schema-mismatched references fail loading, including
on the explicit demo path. Do not invent a baseline or edit a manifest to make an
old bundle appear compatible. Retrain into a new immutable version and evaluate
it before registry publication. Keep old artifacts/configuration for historical
reproduction with their matching code, not rollback into an incompatible runtime.

The continuation's evaluated examples are under artifacts/repro-phase6-drift-*
and a separate local artifacts/drift-registry. Originals were not overwritten.
Set MULENET_REGISTRY_ROOT to that evaluated compatible registry when using Compose;
the default still points to the existing artifacts directory, not an automatic
migration. The registry's registry.json, not MULENET_ACTIVE_MODEL bootstrap
metadata, selects the active candidate. An old root pointer is not silently repaired.

```sh
python scripts/verify_drift.py --models artifacts/repro-phase6-drift-sim-temporal --allow-synthetic
python scripts/verify_evaluation.py --run-id repro-phase6-drift --allow-synthetic
```

The first command writes a constructed replay/shift probe to
reports/drift-validation.json. It is not a live false-alarm or fraud-effectiveness
measurement. The second checks frozen numerical evaluation bytes within the named
run, without replacing published benchmark reports. Run probes sequentially when
they verify immutable artifact checksums; evaluation re-seals its evidence manifest.

### Live Drift Signals

The signed, metrics-scoped ML endpoint exports PSI, KS, KS p-values, observation
count, readiness and review-required signals for the token's tenant only. Process
operational counters remain global to privileged service monitoring; drift windows
do not aggregate tenants. No tenant/account identifier is used as a drift label.
Model and reference hashes distinguish changed baselines even if weights match.

Default live windows retain a bounded observation count and expire samples by a
monotonic age limit. Expiry is applied on collection; it is not a scheduled privacy
erasure guarantee. The implementation caps total window keys and explicitly counts
evictions. Restarts lose these in-memory windows, so readiness must build again.
With insufficient or expired observations, no PSI/KS or review verdict is emitted;
absence is not a healthy/no-drift result. Alert rules must gate on readiness.

Reference rows and score inputs come only from TRAIN. Score references use the
fitted/calibrated model on those rows, so they can differ from validation and
deployment distributions. The default PSI/KS review thresholds are monitoring
heuristics, not validated fraud or customer-harm operating points. Correlated
requests, many feature comparisons and small samples can produce misleading flags.
References contain derived features, not account identifiers, but remain sensitive
model data: do not commit artifacts or expose the reference arrays via metrics.

On review_required, check completeness, ingestion/source changes, model version and
reference hash first. Obtain independently adjudicated labels and apply existing
feedback-quality filters before retraining. Evaluate on held-out splits, shadow
the candidate and require approval before promotion. Do not automatically change
thresholds, hold customers, relabel decisions or promote weights from this signal.

The reproduction entry point has no default dataset. The following explicitly
simulated research run creates fresh temporal and entity-disjoint candidates:

```sh
make setup
make DATASET=sim ALLOW_SYNTHETIC=1 RUN_ID=research-run data train eval
```

The input generator is seeded and existing differing input is never replaced.
Training refuses to overwrite candidate weights; choose a new RUN_ID for another
training run. Evaluation can repeat against frozen candidates and writes under
reports/runs, leaving published benchmark evidence unchanged. This is not the
complete clean-checkout acceptance command or a working frontend demo.

`make DATASET=paysim data` and `make DATASET=amlworld data` verify local raw data
and supplier metadata against their receipts. They do not silently download or
accept licenses. Missing inputs require the documented download_data.py workflow
and explicit supplier-license acknowledgment. PaySim train/eval uses its separate
transaction protocol. AMLworld train/eval runs both full-network USD temporal
models. The evaluation step also replays the fixed entity cohorts, stores the
support reports in the run directory and refreshes their published JSON files.
Unlike the simulator run above, AMLworld evaluation writes published temporal
reports too. Review the diff before publishing.

To replay just the whole-component support check without fitting any weights:

```sh
python scripts/audit_amlworld_network.py --variant HI-Small --verify-entity
python scripts/audit_amlworld_network.py --variant LI-Small --verify-entity
python scripts/aggregate_reports.py
python scripts/render_readme_metrics.py
python scripts/render_readme_metrics.py --check
```

The replay requires the authorized raw files and matching supplier receipts.
It compares the full input digest, original schedule, currency, seed and both
split balances with the frozen audits. A mismatch must be investigated, not
resolved by regenerating the reference. A non-estimable split has null
performance; do not interpret the support bound as recall or as permission
to reshuffle components until a favorable test assignment appears.

`make test` executes Python and Java acceptance checks. On the Windows/WSL setup,
pass `JAVA_TEST_FLAGS=--wsl` when invoking the Windows Python runtime. Java policy
line and branch coverage are gated; this is not a claim of complete backend
coverage. Integration tests require a verified test-model directory, selected
with MULENET_TEST_MODEL_DIR relative to backend, and an actual local ML image.

Train into a new immutable directory. Require held-out evaluation, manifest
verification and schema parity before registry publication. From ml_service,
`python -m model_registry --help` describes init, shadow, canary, promote and
rollback. Synthetic candidates require explicit opt-in. Preserve previous
weights and evidence. Rollback changes selection, not historical decisions or
audit entries. Feedback filtering does not replace retraining approval.

## Incidents

### Local Latency Measurements

```sh
make ALLOW_SYNTHETIC=1 bench
```

This starts an ephemeral Kafka/Postgres/Redis/ML Testcontainers stack and a real
HTTP backend. Select the test model with MULENET_TEST_MODEL_DIR relative to the
backend directory; the image must already exist. Windows/WSL uses
JAVA_TEST_FLAGS=--wsl with the Windows Python runtime. The equivalent entry point
is scripts/bench_latency.py --mode pipeline --allow-synthetic, with optional --wsl.

The Make facade now writes a new measurement to
`reports/runs/<RUN_ID>/latency-pipeline.json` by default, matching train/eval run
isolation. Set `BENCH_OUT=reports/latency-pipeline.json` only for an explicit
published-evidence refresh, then run `make report` to regenerate documentation.
Reproduction must not overwrite published benchmark inputs behind README checks.

The published reports/latency-pipeline.json records raw per-request samples, bootstrap intervals,
model/schema/image identities and exact boundaries. The hot-account workload is
closed-loop; generator-queue time, ingress REST/outbox and external networks are
not included in Kafka-to-SSE timing. Both committed account decisions must arrive
over HTTP SSE, without degraded scoring. ML HTTP includes cache/feature/model
execution and client parsing; snapshot preparation is outside that boundary.
Token creation is included in the HTTP measurement. This is not a bank deployment SLO.

For independent scheduled arrivals, export the same model directory and image
as in the neural probe below. Run the following sequentially from the repository
root. The Maven clean step, receipt paths and raw timing paths are shared across
invocations. Use a fresh RUN_ID and retain each ledger and matching receipt
before repeating the same model.

```sh
uv run --frozen --all-groups python scripts/bench_pipeline.py --allow-synthetic --open-loop --model tabular_graph --out "reports/runs/${RUN_ID}/latency-pipeline-open.json"
uv run --frozen --all-groups python scripts/bench_pipeline.py --allow-synthetic --open-loop --model gnn --out "reports/runs/${RUN_ID}/latency-pipeline-gnn-open.json"
```

The raw files are `.tools/pipeline*-open-latency-raw.json`; Maven receipts
are `reports/pipeline*-open-bench-tests.json`. Check their SHA-256 values
against the corresponding report. The wave's offered rate, client dispatch
delay, completion timestamps and scheduled-to-completion intervals are recorded
per model and boundary. Burst means a short higher-rate wave. A late start does
not move later deadlines. Any missing or degraded decision invalidates the run.
Bootstrap intervals describe the measured requests, not independent hosts or
the sustained capacity of the application.

For a separate neural-path probe, use the same trained simulator bundle and
image as the default benchmark. From the repository root, after provisioning
with the same RUN_ID:

```sh
MULENET_TEST_MODEL_DIR="$PWD/artifacts/${RUN_ID}-sim-temporal" \
MULENET_ML_TEST_IMAGE="mulenet/ml:test-${RUN_ID}" \
uv run --frozen --all-groups python scripts/bench_pipeline.py --allow-synthetic \
  --model gnn --out "reports/runs/${RUN_ID}/latency-pipeline-gnn.json"
```

Only the test container mounts the benchmark factory. It verifies the simulator
bundle and selects GNN in memory without writing weights, thresholds, training
metadata or registry state. Startup includes worker initialization and a
finite-output self-test, outside the measured request interval. Fallback,
model changes or a component that differs from the returned probability fail
the run. Run the two paths sequentially because Maven uses one build directory.
Preserve the raw ledger in `.tools/pipeline-gnn-latency-raw.json` and the
Surefire receipt in `reports/pipeline-gnn-bench-tests.json` with the report.

The benchmark refreshes short-lived SSE credentials and resumes by cursor. It
rejects missing, failed or degraded runs; it does not reuse earlier measurements.
Stage Prometheus histograms use only bounded stage/outcome labels. Backend JSON
logs carry correlation IDs during ML processing without logging event bodies or
credentials. A production collector/dashboard and complete OpenTelemetry traces
are still pending; the timer instrumentation alone does not complete that work.

Stop ingestion when authenticity or tenant isolation is doubtful. Preserve the
ledger, append-only audit chain and trusted external audit head. Revoke leaked
provider credentials at the provider; rotate affected installation keys and
sessions and prove old tokens fail. Source deletion is not credential revocation.
Git history is not rewritten automatically.

ML outages must produce explicit degraded decisions and internal SOFT_HOLD
review, not fabricated scores. Review expiry/release and audit every override.
Replay a DLQ item only after fixing its cause and checking its original identity.
Deduplication does not authorize changing a transaction.

## Remaining Operations Work

Full Compose/UI smoke acceptance, cross-stage traces, live load measurement,
retention/erasure, authenticated metrics collection and complete retraining
approval remain unfinished. Follow DOD_CHECKLIST.md, not the existence of this
document, when assessing readiness.
