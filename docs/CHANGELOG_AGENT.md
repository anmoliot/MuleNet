# Agent Execution Log

## Phase 0: Evidence Audit

Baseline: `85b10e6e5df87f6ce7f44bb2ea6e12e66d65cf8a`.
Changes: docs/AUDIT.md, docs/ARCHITECTURE.md, docs/DECISIONS.md, this log.
No application code, dependency, model, infrastructure, or README changes.

Commands and observed summaries:

```text
Get-Item -LiteralPath C:\Users\Anmol\OneDrive\Desktop\MuleNet
FAIL: configured path did not exist.
git ls-remote https://github.com/anmoliot/MuleNet.git HEAD
Sandbox DNS failed; approved retry succeeded at the baseline SHA above.
git clone https://github.com/anmoliot/MuleNet.git C:\Users\Anmol\OneDrive\Desktop\MuleNet
PASS: fresh clone, no existing local files overwritten.
git status --short --branch
PASS: clean main tracking origin/main before docs edits.
git switch -c phase-0-audit
Sandbox .git write denied; approved retry succeeded.
rg --files -g AGENTS.md -g '!node_modules/**' -g '!venv/**' -g '!**/__pycache__/**'
No repository AGENTS.md found.
rg -n 'GATv2|GATConv|GINEConv|NeighborLoader|torch_geometric|import torch|tanh|model_metadata|train_test_split|time_split|best_threshold' ml_service MuleNet_Kaggle_Trainer.ipynb
No PyG implementation/export found; offline tanh/ridge and random split found.
git ls-files .github reports '*csv' '*env*' '*lock*' '*train_gnn*' '*train_xgboost*' '*Keycloak*'
Only plotted legacy metrics under reports; no CSV data or train_gnn/train_xgboost modules.
Get-Command python,uv,docker,java,mvn,node,npm,make,gitleaks -ErrorAction SilentlyContinue
Python, Java (default Java 8), Maven, Node, npm found.
uv, Docker CLI, make and gitleaks not found in PATH. Not acceptance evidence for runtime stack.
```

Source inspection used Get-Content and rg -n on training, serving, config, schema,
controllers, policies, Kafka/Celery, frontend, CI, and tracked metadata. Detailed
file:line quotations are in AUDIT.md. No historical metric was reproduced or
endorsed. No live auth/seed/freeze operation was invoked.

Acceptance check (PowerShell, exit 0):

```powershell
$ErrorActionPreference='Stop'; $audit = Get-Content docs/AUDIT.md -Raw; $refs = [regex]::Matches($audit, '\| `([^`]+):(\d+)` \| `(.+?)` \|'); foreach ($ref in $refs) { $source = Get-Content -LiteralPath $ref.Groups[1].Value; $line = [int]$ref.Groups[2].Value; if ($line -gt $source.Count -or -not $source[$line-1].Contains($ref.Groups[3].Value)) { throw "Invalid evidence: $($ref.Value)" } }; if ($refs.Count -ne 60) { throw 'Incomplete audit' }; Write-Output "PASS: $($refs.Count) exact file:line quotations"; $changed = @(git status --porcelain); if ($changed | Where-Object { $_ -notmatch '^\?\? docs/' }) { throw 'Non-doc change in Phase 0' }; Write-Output 'PASS: docs-only Phase 0'; git diff --check
```

Output: `PASS: 60 exact file:line quotations`; `PASS: docs-only Phase 0`;
diff whitespace check clean. Line references were mechanically reconciled against
exact source substrings, then independently verified. Initial verification found
incorrect offsets; these were corrected before acceptance. This is documentation
acceptance only, not passing application/integration/security/evaluation tests.

Claims removed/downgraded: audit quarantines historical performance, recovery,
direct-registry, real-data and GNN-attribution claims; README rewrite is Phase 8.

## Phase 1: Reference Data Foundation

Branch: phase-1-data-foundation, based on the Phase 0 audit commit.
Scope: shared deterministic as-of features, future-window labels, leakage checks,
strict CSV/JSON loaders, opt-in typology simulation, batch materialization and an
isolated authenticated feature-only HTTP factory. This is not a replacement for
the legacy scoring service and not a model-performance benchmark.

Files changed:

- .gitignore (local dataset/cache exclusions).
- ml_service/mulenet_core/__init__.py, schema.py, graph.py, features.py, labels.py, splits.py, io.py.
- ml_service/simulation/__init__.py, generator.py.
- ml_service/training/build_dataset.py and ml_service/feature_service.py.
- ml_service/tests/test_features_parity.py, test_splits_no_leakage.py, test_dataset_io.py, test_data_download.py.
- scripts/download_data.py and scripts/verify_data_foundation.py.
- data/README.md, docs/FEATURE_CONTRACT.md, docs/DECISIONS.md, docs/DOD_CHECKLIST.md and this log.
- reports/phase1-foundation.json (generated, never hand-edited).

Commands and output summaries:

```text
git switch -c phase-1-data-foundation
PASS: separate phase branch; main untouched.
python -m pytest ml_service/tests/test_features_parity.py ml_service/tests/test_splits_no_leakage.py ml_service/tests/test_dataset_io.py -q
PASS: initial feature/split/loader suite, before HTTP/downloader and additional oracle coverage.
python scripts/verify_data_foundation.py
PASS: 15 tests, including 1,000 randomized offline/online as-of comparisons at absolute tolerance 1e-9, zero relative tolerance; no skipped tests.
PASS: future-edge/label independence, hand-computed feature oracles, temporal purging, component/ring isolation, malicious leakage injection rejection.
PASS: strict feature HTTP contract, missing/arbitrary credentials rejected, future balance/label exclusion, duplicate-ID idempotency and conflicts.
PASS: same-seed generator produces identical bytes; artifact receipt written to reports/phase1-foundation.json.
```

The verification script's actual pytest subprocess is:
`python -m pytest ml_service/tests -q -o junit_family=legacy --junitxml=<temporary-path>/tests.xml`.
Test counts and parity evidence are parsed from JUnit, not manually assigned.
Report includes generated-data hash, source hash, feature-schema hash and actual
package/runtime versions. It intentionally contains no model-performance metric.

```text
# Working directory: ml_service
python -m simulation.generator --allow-synthetic --out ../data/generated/acceptance-a.json
python -m simulation.generator --allow-synthetic --out ../data/generated/acceptance-b.json
PASS: both emitted SHA-256 29c8264acfd5a3a0e14bb16fe92f68e867b69b7143abf6a447298668ae62168f.
python -m simulation.generator --out ../data/generated/refused.json
EXPECTED REFUSAL (exit 2): Synthetic generation requires explicit --allow-synthetic.
# Working directory: repository root
Get-FileHash data/generated/acceptance-a.json,data/generated/acceptance-b.json -Algorithm SHA256
PASS: identical hashes matching the generator receipt.
python scripts/download_data.py --dataset amlworld --variant HI-Small --license-acknowledged CDLA-Sharing-1.0
BLOCKED (exit 1): Kaggle credentials absent. No data substituted and no download receipt created.
git check-ignore data/generated/acceptance-a.json data/generated/acceptance-b.json
PASS: both generated datasets excluded from version control.
git diff --check
PASS: whitespace check clean (Git may warn about future LF/CRLF conversion).
```

Syntax check (no bytecode/model writes):

```powershell
python -c "import ast,pathlib; paths=list(pathlib.Path('ml_service/mulenet_core').glob('*.py'))+list(pathlib.Path('ml_service/simulation').glob('*.py'))+list(pathlib.Path('ml_service/tests').glob('test_*.py'))+[pathlib.Path(p) for p in ['ml_service/feature_service.py','ml_service/training/build_dataset.py','scripts/download_data.py','scripts/verify_data_foundation.py']]; [ast.parse(p.read_text(encoding='utf-8'), filename=str(p)) for p in paths]; print('PASS: syntax checked',len(paths),'new Python files')"
```

Output: `PASS: syntax checked 17 new Python files`.

Warnings disclosed: the installed Starlette TestClient warns that its httpx
transport is deprecated. The host's pyreadline3 destructor prints a Windows handle
error during interpreter shutdown; pytest and the verifier still return exit 0.
These are not represented as a clean supply-chain/security scan. Dependency locks,
clean-environment reproduction, full legacy regression tests and CI remain undone.

Acceptance: foundation checks pass; authorized dataset acquisition and migration
of legacy scoring/training/evaluation callers remain incomplete. Downloader
positive-path tests use a mocked CLI fixture, NOT an authenticated real download.
User explicitly said benchmark inputs will be provided later. The next model/
benchmark phase cannot earn acceptance without them. No full-phase/overall DOD
completion, main CI health, predictive performance or production safety is claimed.

Claims removed/downgraded: new simulator output is explicitly synthetic; PaySim
is documented as simulated, balance availability is time-bounded, and no direct
I4C/NCRP connection or economic benefit is claimed. Existing README claims are
unchanged and remain quarantined by the audit until the artifact-based rewrite.

Repeat-run report-byte check (exit 0):

```text
(Get-FileHash reports/phase1-foundation.json -Algorithm SHA256).Hash
python scripts/verify_data_foundation.py
(Get-FileHash reports/phase1-foundation.json -Algorithm SHA256).Hash
```

Both report hashes:
`9192ff06110df38ab8ec83164798b32463f847da5305784c3df1c3dfd524fa35`.
Both executions passed the entire foundation suite. No wall-clock timing or
temporary path is embedded in the receipt. Baseline source-quotation verification
was rerun and all audit quotations still resolve. No phase acceptance beyond
this documented reference-foundation scope is implied.

## Phase 2: Candidate Models and Public Data Acquisition

Branch: phase-2-models. Changed files: new mulenet_core/artifacts.py and models.py;
training/train_tabular.py, train_gnn.py, experiment.py; explain.py and drift.py;
model/downloader tests; public downloader mode; bounded graph-stat caching;
scripts/record_tests.py; dataset receipts; data notes and decisions. Model binaries
and raw data are ignored. The active legacy serving path is not yet migrated.

Commands actually executed:

```text
python -m venv .venv --system-site-packages
.venv\Scripts\python.exe -m pip install uv skops torch-geometric shap ruff mypy types-networkx pytest-cov pip-audit
.venv\Scripts\python.exe -m pip install --only-binary=:all: pyg_lib torch_scatter torch_sparse -f https://data.pyg.org/whl/torch-2.12.0+cpu.html
PASS: project-local dependencies installed; inherited host packages remain a reproducibility limitation until the locked setup phase.
```

The direct NeighborLoader probe produced a sampled PyG Data batch, not a stub.
The public notebook API was read without executing notebook cells; its random
split and post-transfer balance features are documented in data/README.md.
Public supplier metadata confirmed licenses and versioned anonymous download URLs.

```text
.venv\Scripts\python.exe scripts/download_data.py --dataset paysim --variant default --license-acknowledged CC-BY-SA-4.0 --public
.venv\Scripts\python.exe scripts/download_data.py --dataset amlworld --variant HI-Small --license-acknowledged CDLA-Sharing-1.0 --public
.venv\Scripts\python.exe scripts/download_data.py --dataset amlworld --variant LI-Small --license-acknowledged CDLA-Sharing-1.0 --public
PASS: requested files downloaded; supplier metadata, version, license and content hashes recorded in reports/data-*.json. No raw data committed.
.venv\Scripts\python.exe -m pytest ml_service/tests/test_models.py ml_service/tests/test_data_download.py -q
PASS: model/loader checks after fixing two failures described below.
.venv\Scripts\python.exe scripts/record_tests.py --phase models ml_service/tests
PASS: measured outcomes are in reports/models-tests.json; no skipped tests accepted as passing.
```

From ml_service, explicit demo training:

```text
..\.venv\Scripts\python.exe -m training.experiment --dataset sim --data ../data/generated/training-demo.json --split temporal --out ../artifacts/demo-temporal-v2 --allow-synthetic --epochs 20
..\.venv\Scripts\python.exe -m training.experiment --dataset sim --data ../data/generated/training-demo.json --split entity --out ../artifacts/demo-entity --allow-synthetic --epochs 20
PASS: actual XGBoost + edge-aware GATv2/JumpingKnowledge models trained; early stopping, calibration/thresholds and OOF meta fitting use validation only.
```

The input was generated through the repository generator with seed/configuration
recorded in its JSON, using a small development fixture. Training reports are
script-written reports/training-sim-*.json, not external benchmark claims.
Both runs chose tabular-plus-graph as the default deep path on validation; no
test-set comparison was used for that choice. Final low-FPR test performance is
pending Phase 3, not inferred from training or validation.

Failures found and fixed: NeighborLoader attempted to index string account IDs;
tensor-only training batches now keep IDs outside the sampler. skops correctly
rejected sklearn.tree._tree.Tree; only that expected tree type and the reviewed
isotonic interpolator are explicitly permitted, never the entire unknown-type
list. Integrity/schema tests reject tampered artifacts before parser invocation.
Dynamic empty-edge inference, TreeSHAP, actual GNNExplainer edge masks, cold
reference features and drift-shift tests ran. Initial ruff findings are not yet
a passing lint gate; formatting/strict typing are part of the CI phase.

Known warnings: inherited requests dependency mismatch; PyTorch TorchScript and
PyG annotation deprecations; the host TestClient transport deprecation. These are
disclosed, not suppressed or represented as a clean supply-chain scan.

Acceptance scope: candidate training, export/reload, explicit data opt-in and
artifact rejection checks pass. Full report/ablation/robustness acceptance is
performed in Phase 3; production service replacement and old pickle retirement
remain required. Claims downgraded: a real GNN is now implemented, but it is not
assumed to improve results or earn serving latency. Dataset acquisition no longer
depends on missing credentials; every downloaded benchmark is still simulated.

After adding explicit manifest metrics-file/hash consistency, both training
commands were repeated into new immutable directories demo-temporal-v3 and
demo-entity-v2. Those candidates replace the earlier development bundles for
subsequent evaluation; no manifest fields or model metrics were hand-edited.

## Phase 3: Evaluation Evidence (In Progress)

Changed: deterministic bootstrap metrics, frozen-candidate evaluation, robustness,
terminal-credit lead-time diagnostics, calibrated probability validation, full
PaySim temporal evaluation, source inventories and label-independent AML cohorts.
All report values are written by scripts, including non-estimability diagnostics.

Commands executed from ml_service unless prefixed scripts/:

```text
python ../scripts/profile_datasets.py --help
python -m eval.run_eval --dataset sim --split temporal --data ../data/generated/training-demo.json --models ../artifacts/demo-temporal-v3 --out ../reports/metrics-sim-temporal.json --allow-synthetic
python -m eval.run_eval --dataset sim --split entity --data ../data/generated/training-demo.json --models ../artifacts/demo-entity-v2 --out ../reports/metrics-sim-entity.json --allow-synthetic
python -m eval.paysim --data ../data/raw/paysim/PS_20174392719_1491204439457_log.csv --models ../artifacts/paysim-temporal-v2 --train
python -m eval.paysim --data ../data/raw/paysim/PS_20174392719_1491204439457_log.csv --models ../artifacts/paysim-temporal-v2
python -m eval.amlworld --variant HI-Small
python -m eval.amlworld --variant LI-Small
python scripts/aggregate_reports.py
python scripts/record_tests.py --phase evaluation ml_service/tests
python scripts/bench_latency.py --mode model --models artifacts/demo-temporal-v3 --allow-synthetic
```

Output summary: candidate evaluations and full PaySim temporal evaluation exit
successfully; reports contain bootstrap confidence intervals and scope warnings.
AML reports explicitly say not_estimable with null performance, not fabricated
AUCs. Aggregator retains production_approved=false. Test receipt is
reports/evaluation-tests.json; latency receipt reports individual calls, not
batch-time/row. It explicitly excludes features, HTTP, Kafka, policy and SSE.

Initial full PaySim evaluation failed on isotonic interpolation outside the
unit interval; a shared, tested roundoff-only bound fixes representation error.
The report includes correction diagnostics. Larger invalid probabilities fail.
Expensive initial AML feature builds were cancelled, not called passing runs;
label-only preflight now diagnoses insufficient classes before model fitting.

Acceptance remains OPEN: full connected-network AMLworld evaluation and complete
Kafka-to-SSE latency are not implemented. Frozen-report repeatability is checked
separately; a model-only latency result is never described as end-to-end.
Claims downgraded: the supplied PaySim notebook is not topology evidence;
terminal-credit coverage is not money recovered; a clean bootstrap interval at
zero false alarms does not prove zero population risk (exact intervals included).

```text
python scripts/verify_evaluation.py
PASS: reports/evaluation-reproducibility.json records byte-identical temporal and entity numerical reports.
```

Visual check: the generated PaySim pre-transfer PR plot is nonblank, axes are
labelled and fit without overlap. This is report QA, not a performance assertion.
The supplied older attachment requested preserving legacy components; the newer
phased security/evaluation specification supersedes those preservation requests
where they conflict with safe model serving and platform hardening.

## Phase 4: Tested Platform Checkpoint

Changed: strict internal scoring API and exported OpenAPI, generated Java client,
deadline-isolated GNN fallback, content-addressed Redis snapshots, Spring JDBC
ledger/decisions, versioned policy, durable outbox, keyed KRaft ingestion, encrypted
DLQ/replay, review workflow/expiry, audit chain, tokenization/encryption, scoped
SSE and explicit per-install demo authentication. Legacy controllers, consumers,
initializers and security chains are excluded from the default platform profile.
Deployment support now uses non-root service images, separate migration/runtime
DB credentials and internal-only Redis/ML/Kafka. See PLATFORM_CONTRACT.md for limits.

```text
python scripts/record_tests.py --phase serving ml_service/tests/test_serving.py
PASS: reports/serving-tests.json; actual artifact-backed HTTP tests, tenant/scope rejection, hard-process timeout, registry shadow/canary/rollback.
uv run --isolated --frozen --all-groups python scripts/record_tests.py --phase platform-python ml_service/tests
PASS: reports/platform-python-tests.json; no inherited packages or skipped tests, source unchanged during the run.
python scripts/record_tests.py --phase feedback ml_service/tests/test_feedback.py
PASS: reports/feedback-tests.json; disagreement, missing independent review and immature adjudication quarantined.
python scripts/record_tests.py --phase platform-tools ml_service/tests/test_platform_tools.py
PASS: reports/platform-tools-tests.json; exclusive unique secret generation, audit tamper/order/truncation rejection.
python scripts/export_openapi.py --models artifacts/demo-temporal-v3 --allow-synthetic
PASS: actual application schema exported to contracts/ml-openapi.json; generated sources are not edited.
python scripts/record_maven_tests.py --wsl
PASS: reports/platform-tests.json; BUILD SUCCESS, no failed/skipped checks, source unchanged.
sh scripts/bootstrap_secrets.sh --demo --out .tools/bootstrap-smoke.env
PASS: wrapper executed without overwriting installation secrets or printing passwords.
```

The Maven recorder executes Maven with Java from the installed WSL runtime and
derives outcomes only from newly written Surefire XML. It does not count stale
test files after a compilation failure. Its integration scenario runs actual
Kafka, PostgreSQL, Redis and artifact-backed ML containers: healthy decisions,
duplicate/conflicting delivery, encrypted DLQ, injected ML outage, null degraded
probability, authorization, manual/automatic release, cross-tenant reads and
immutable audit/policy storage all assert successfully. The API client regression
also verifies long timestamps and nonempty strict request serialization.

Executed registry commands from ml_service, all with explicit --allow-synthetic:

```text
python -m model_registry init --root ../artifacts --version demo-temporal-v3 --allow-synthetic
python -m model_registry shadow --root ../artifacts --version demo-entity-v2 --allow-synthetic
python -m model_registry canary --root ../artifacts --version demo-entity-v2 --percentage 25 --allow-synthetic
python -m model_registry promote --root ../artifacts --version demo-entity-v2 --allow-synthetic
python -m model_registry rollback --root ../artifacts --allow-synthetic
PASS: active pointer restored to demo-temporal-v3; shadow does not affect policy.
```

Failures found, not hidden: the previous Mockito agent could not self-attach;
subclass mocks expose two existing fixture errors, repaired in the tests. Docker
rejected the old Testcontainers API client; a compatible release fixes it without
weakening Docker. Real scoring then exposed the old generator's empty-map
serialization bug. Official normalization and a compatible Spring patch fix it;
the closed server schemas remain strict. A premature manual Spring shutdown
caused teardown failure and was removed. A killed GNN could leave a queue feeder
blocked; cancellation now permits clean process exit. The log recorder's Windows
text decoding failure is fixed with explicit UTF-8, not by dropping failed tests.

Acceptance scope: the real-stack core replay/degradation gate passes. This is not
completion of every platform requirement: large-network adjacency scalability,
automatic verified-evidence feedback retraining and multi-version neural rollout
remain open. Case adjudication is quality-gated but never silently converted to
transaction truth. India signals unsupported by the schema are not invented.
Claims downgraded: no bank freeze execution, regulatory certification, actual
government watchlist access, exactly-once distributed transport or production
readiness. Container rebuild and broader security/CI/UI checks continue next.

## Phase 5: Security Checkpoint, Acceptance Still Open

Changed: removed the retired Java/ML execution paths, pickle bundles and unpinned
legacy installer files; preserved historical DB migrations but revoked runtime
access to legacy tables. Added purpose-separated service/ingestion/SSE signing,
strict JSON/input limits, bounded rate limits, encrypted bounded DLQ handling,
OIDC transport validation, admin-only tenant profile configuration and positive
tenant-scoped SSE assertions. Secrets are exclusive per-install values and never
printed. Added threat/privacy/setup notes, history triage, dependency/image scan
receipts, a fail-closed aggregate gate, pinned security workflow actions and
dependency-update configuration. The README default credential was removed.

Executed commands below use the clean uv-created runtime under .tools/runtime on
Windows; the Java recorder uses the installed WSL Java/Maven/Docker environment.

```text
uv lock
PASS: lock resolves the pinned scientific stack for the updated Python maintenance release.
UV_PROJECT_ENVIRONMENT=.tools/runtime uv sync --frozen --all-groups
PASS: clean runtime created without inherited system site packages.
python scripts/record_tests.py --phase security-python
PASS: reports/security-python-tests.json; no failures/skips and source/lock unchanged during the final run.
python scripts/record_maven_tests.py --wsl
PASS: reports/platform-tests.json; BUILD SUCCESS, actual patched ML container, no failed/skipped cases, source unchanged.
python scripts/configure_keycloak.py
PASS: reports/keycloak-configuration.json; admin-only tenant edit and disabled unmanaged attributes read back from the local running identity provider; no users created.
python scripts/audit_python.py --uv .venv/Scripts/uv.exe
PASS: reports/python-security.json; no known runtime/upstream-mapped advisories and no unhandled skipped packages.
npm ci --ignore-scripts --no-fund --no-audit
npm update --save --save-exact --ignore-scripts --no-fund --no-audit
PASS: exact direct dependency pins and refreshed lockfile installed.
python scripts/audit_frontend.py
PASS: reports/npm-audit.json; no advisories after compatible updates.
npm run build
PASS: production bundle built; existing size/Tailwind/config warnings remain for frontend work.
python scripts/check_unsafe_paths.py
PASS: reports/unsafe-paths.json; no forbidden deserialization calls in current Python source.
docker run --rm -v "$PWD:/repo:ro" -v "$PWD/reports:/reports" zricethezav/gitleaks:v8.30.1 git /repo --log-opts=--all --redact --report-format json --report-path /reports/gitleaks-history.json
FINDINGS: historical public signing defaults and generated source checksum matches; raw report redacted.
python scripts/triage_secrets.py
PASS: no untriaged historical findings; external installation credential rotation remains unverified.
mvn -B -ntp cyclonedx:makeAggregateBom
PASS: reports/sbom-backend.json generated and validated from the Maven dependency graph.
docker compose build backend ml_service
PASS: updated Python/OS runtime image and backend image built; unused global pip removed.
trivy image --timeout 30m --quiet --scanners vuln --format json --output reports/trivy-ml.json --exit-code 1 mulenet/ml:local
FAIL: remaining vendor-unfixed Debian advisories; no available fixes or Python-package findings remain in that scan. No severity filters or ignore list used.
python scripts/security_gate.py
FAIL: reports/security-gate.json honestly retains unfinished or failed scan gates. This is not full Phase 5 acceptance.
```

Failures investigated: Keycloak rejects a literal DISABLED unmanaged-attribute
enum; its actual API requires null, verified by read-back and a regression test.
Intermediate test runs had passing assertions but their receipts rejected source
edits made during execution; only the final unchanged-snapshot results count.
The first backend Trivy run timed out downloading its Java database; a bounded
longer retry uses the completed cache. OWASP's newer scanner had an anonymous-NVD
key regression; a compatible pinned release was used without invented credentials.
Initial Python/frontend scans found vulnerable pins. Compatible fixed releases,
official matching sampler wheels and actual model/export tests address those
findings; CPU wheel advisory mappings are explicit rather than silent skips.

Claims not made: clean image scan, hosted CI green, complete risk remediation,
remote credential rotation, production compliance or full project completion.
Remaining distribution advisories are open in SECURITY_EXCEPTIONS.md, not waived.
The local Keycloak verification service was stopped after its check completed.

Final Java scan follow-up: `mvn dependency-check:check` completed using the cached
database and failed with actual findings. Compatible explicit patch overrides
were applied for Jackson, Tomcat, PostgreSQL, Log4j and Kafka compression
libraries; the Alpine image packages were upgraded. The subsequent dependency
scan reports only Spring Framework/Security findings. The operator confirmed
that authorized enterprise repository access will be configured locally. Until
then, no corresponding finding is suppressed and Phase 5 is not declared done.
The SBOM goal is run separately because Maven correctly stops after the failed
vulnerability goal. A regenerated image scan and integration checks verify the
patched dependency graph; their generated receipts are the acceptance evidence.

Publication checkpoint requested by the operator:

```text
trivy image --timeout 30m --scanners vuln --format json --output reports/trivy-backend.json --exit-code 1 mulenet/backend:local
FAIL: completed scan; remaining Java findings concern spring-webmvc. The Alpine result has no listed vulnerabilities.
python scripts/security_gate.py
FAIL: Python, npm, unsafe-path, secret-triage and unchanged-source test receipts pass; OWASP and both container gates remain failed.
git diff --cached --check
PASS: no staged whitespace errors. Staged path review excludes local secrets, raw data, model artifacts and tool environments.
```

This is a publishable research checkpoint on the phase branch, not a declaration
of security acceptance or production readiness. Main is not merged or modified.

Pre-push verification found generated source checksums and the official Python
image's public signing-key fingerprint, not a new installation secret. The
fingerprint classification checks exact parsed metadata and has a negative test.
`python -m pytest ml_service/tests/test_security_tools.py -q` passed; running
`scripts/triage_secrets.py` on the full-history pre-push report then returned no
untriaged findings. Historical public defaults remain disclosed and require
rotation in any old installation. Local raw scanner output is redacted.

## Publication and Reproducibility Follow-Up: In Progress

The operator requested publication before continuation. The unchanged-source
Python suite passed, the phase checkpoint was committed and pre-push full-history
triage passed for the scanner rules available at that time. Commands:

```text
git push --atomic -u origin phase-0-audit phase-1-data-foundation phase-2-models phase-3-evaluation phase-4-platform phase-5-security
PASS: all named branches published; no force push or main update by the agent.
git fetch origin
PASS: observed the operator's squash-merged phase checkpoints on main.
git diff --stat phase-5-security origin/main
PASS: identical content at that checkpoint.
git rebase --autostash --onto origin/main phase-5-security phase-6-reproducibility
PASS: based the unpushed continuation on the operator's new main; current changes preserved.
```

The subsequent repository-listing request exposed an important gap: root
documents/launchers still advertised retired code and unsupported results, and
render.yaml retained a literal provider credential missed by default Gitleaks.
It was not used to access the provider. Removed the retired deployment/launcher,
notebook, duplicate pytest/flake8 configuration and stale root pitch/metric/model
documents. Added current research model/runbook notes, generated README tables,
hygiene regression tests and a specific deployment-secret scanner rule. The
expanded scan now fails on the historical provider secret. Revocation is NOT
verified, and neither source removal nor earlier scan success closes that risk.

Other changes: explicit repository lint configuration; strict core types with
narrow untyped-library boundaries; formatting of the active Python sources;
fresh seeded training/evaluation golden regression; per-file branch-aware core
coverage enforcement; initial Make targets, hooks and cross-platform CI workflow.
The complete platform/observability/Make acceptance is still unfinished.

```text
python -m mypy
PASS: strict checks on the entire mulenet_core package.
python -m ruff check ml_service scripts
python -m ruff format --check ml_service scripts
PASS: lint and formatting checks.
python -m pytest --cov --cov-report=json:reports/coverage-python.json --cov-report=term-missing -q
PASS: initial measured core coverage above the requested gate; detailed evidence in JSON. Later tests add invalid transaction-input branches.
python scripts/eval_smoke.py --allow-synthetic --update-golden
PASS: golden JSON generated from actual fresh training and held-out evaluation, not edited metrics.
python scripts/eval_smoke.py --allow-synthetic
PASS: fresh retraining/evaluation matched golden within the stated numerical tolerance; no golden update on comparison.
python scripts/render_readme_metrics.py
python scripts/render_readme_metrics.py --check
PASS: generated tables and source-hash receipt; check mode confirms no hand-edited values.
python scripts/check_repo_hygiene.py
PASS: retired paths absent, README links resolve, unsupported legacy claims absent.
python -m pytest ml_service/tests/test_security_tools.py ml_service/tests/test_reproducibility.py -q
PASS: focused renderer, golden-comparison, hygiene, scanner and security regression tests.
gitleaks git . --config .gitleaks.toml --log-opts=--all --redact --report-format json --report-path reports/gitleaks-history.json
FINDINGS: expanded full-history scan detects the provider credential; report redacted.
python scripts/triage_secrets.py
FAIL: provider finding remains blocking; no permissive allowlist added.
make PYTHON=.tools/runtime/Scripts/python.exe lint-python
PASS through WSL make: all underlying checks pass.
uv run --frozen --all-groups pre-commit run --all-files
PASS with access to the existing uv cache. The initial sandboxed attempt failed on cache writes and was rerun with authorization.
```

Claims removed/downgraded: enterprise-grade readiness, direct government access,
legacy perfect topology scores, amortized batch timing described as transaction
latency, seeded fund recovery, real-world PaySim characterization, automatic bank
freezes and a working full-stack/UI quick start. Current README instead reports
measured simulation results and plainly identifies unmeasured or unfinished work.

### Explicit Reproduction and Java Coverage Continuation

Added scripts/reproduce.py with required dataset selection, explicit simulator
consent, deterministic input preservation, verified supplier/data hashes,
immutable run-specific model directories and run-scoped evaluation reports.
Added data/train/eval and Python/Java test Make targets. Full-network AMLworld
training/evaluation remains deliberately rejected, not replaced by a small cohort.
The runbook documents this boundary and the existing licensing workflow.

Added ReviewPolicy unit oracles and pinned JaCoCo line/branch gates on that policy
class. This narrow coverage scope is not full-backend coverage. Java acceptance
now runs through Maven verify and records policy counters. The CI integration
job generates and trains its own explicit simulator fixture and builds the ML
image before running real Testcontainers acceptance; hosted execution remains
unverified. MULENET_TEST_MODEL_DIR selects that candidate without hardcoding a
developer's filesystem. No new public benchmark result is claimed.

```text
make PYTHON=.tools/runtime/Scripts/python.exe DATASET=sim ALLOW_SYNTHETIC=1 RUN_ID=repro-phase6 EPOCHS=2 data train eval
PASS: actual fresh temporal/entity candidates trained and evaluated; generated evidence under reports/runs/repro-phase6, including uncertainty, typology and adversarial sections.
python scripts/reproduce.py data --dataset amlworld --run-id primary-input-check
PASS: both small raw benchmark files and supplier metadata match acquisition receipts; this is input verification, not model performance.
python scripts/reproduce.py data --dataset paysim --run-id paysim-input-check
PASS: raw benchmark and supplier metadata hashes verified.
python scripts/reproduce.py train --dataset amlworld --run-id refusal-check
EXPECTED FAIL: full-network training is unimplemented; no synthetic or cohort fallback and no success report.
python scripts/reproduce.py data --dataset sim
EXPECTED FAIL: explicit --allow-synthetic required.
python -m pytest ml_service/tests/test_reproduction_commands.py -q
PASS: deterministic input, non-overwrite, opt-in, unsafe-run-id, provenance-tamper and primary-evaluation refusal oracles.
python scripts/record_tests.py --phase security-python --coverage
PASS: unchanged-source full suite and every core-file coverage gate; generated receipt records exact outcomes and branch coverage. Framework deprecation/tracing warnings retained.
python scripts/record_maven_tests.py --wsl
PASS: actual stack tests, contract/security/privacy tests and new policy tests; unchanged Java sources, Maven BUILD SUCCESS and policy line/branch coverage gates satisfied.
uv run --frozen --all-groups pre-commit run --all-files
PASS: final reproduction-source snapshot passes hooks.
python scripts/render_readme_metrics.py --check
python scripts/check_repo_hygiene.py
PASS: generated README matches evidence and retired paths remain absent.
```

The initial direct Docker rebuild failed because the local WSL CLI lacked its
BuildKit plugin. Installed the packaged docker-buildx tool with authorization and
retried using docker buildx build --load. The Dockerfile's pinned dependency and
cache-mount requirements were not weakened to hide the environment failure.
The current phase is still in progress: no observability, full-stack UI/demo,
end-to-end benchmark or complete security/clean-checkout acceptance is claimed.

Current-source fixture follow-up:

```text
MULENET_TEST_MODEL_DIR=../artifacts/repro-phase6-sim-temporal python scripts/record_maven_tests.py --wsl
PASS: the rebuilt service code and freshly reproduced candidate pass the real stack and policy coverage checks; reports/platform-tests.json records the unchanged-source result.
docker buildx build --load -f ml_service/Dockerfile -t mulenet/ml:local .
PASS for the current-service rebuild. Its subsequent full vulnerability scan failed and exposed an available libzstd distribution fix in the cached OS layer.
```

The package-update layer is now invalidated through OS_PATCH_EPOCH and the new
build installs the available vendor patch. That is not a clean-image claim:
final scan evidence, including all remaining findings, is required. Updated
ARCHITECTURE.md separates the current platform map from the preserved baseline
audit and keeps unmeasured full-path latency stages explicitly empty.

Final patch verification:

```text
apt-get install -y docker-buildx=0.30.1-0ubuntu1
PASS: authorized installation of the missing local build tool.
docker buildx build --load -f ml_service/Dockerfile -t mulenet/ml:local .
PASS: OS_PATCH_EPOCH invalidates the stale apt layer and the available vendor libzstd patch is installed.
docker run --rm --network none -v "$PWD/artifacts/repro-phase6-sim-temporal:/models:ro" --entrypoint /app/.venv/bin/python mulenet/ml:local -c "from pathlib import Path; import numpy as np; import torch; from mulenet_core.models import ModelBundle; b=ModelBundle(Path('/models'),allow_synthetic=True); assert np.isfinite(b.graph_tabular.predict_proba(np.zeros((1,len(b.names))))).all(); assert torch.isfinite(b.gnn(torch.zeros(1,len(b.names)),torch.empty((2,0),dtype=torch.long),torch.empty((0,3)))).all(); print('PASS: verified bundle, tabular prediction and GNN export execute in patched non-root image')"
PASS: safe candidate loading and both inference paths execute in the patched image, without network access. TorchScript deprecation warning retained.
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock:ro -v "$PWD/reports:/reports" -v mulenet_trivy_cache:/cache aquasec/trivy:0.76.2 image --cache-dir /cache --timeout 30m --quiet --scanners vuln --format json --output /reports/trivy-ml.json --exit-code 1 mulenet/ml:local
FAIL: updated report has remaining vendor-unfixed findings; no available fixed-version findings and no libzstd advisory remain. No severity suppression used.
python scripts/security_gate.py
FAIL: security findings and provider revocation remain open; passing Python/Java receipts do not override those gates.
git diff --check
PASS: no whitespace errors; line-ending normalization warnings are not test failures.
```

This local checkpoint remains on phase-6-reproducibility without declaring the
phase finished. The newly added hosted jobs have not been reported as executed.

### Actual-Network Latency and Initial Stage Observability

Extracted the existing container/property setup into PlatformTestStack so the
correctness and real-network benchmark use the same dependency/authentication
configuration. PlatformLatencyTest starts an actual embedded HTTP server, reads
authenticated SSE with renewable short-lived tokens/cursor resumption, publishes
signed Kafka input and correlates both persisted account decisions. Individual
monotonic durations and model/schema/image identities are recorded, with no
batch-duration division. The wrapper bootstraps request-level quantiles, rejects
degraded/incomplete runs and removes old raw input before execution so failures
cannot reuse earlier measurements.

New/changed: scripts/bench_pipeline.py, scripts/bench_latency.py pipeline mode,
Make bench target, actual-network CI step, regression tests, shared Java fixture
and latency test, StageTelemetry and callers/tests. README/current architecture
timing tables are rendered from reports. The selected graph-tabular candidate is
measured, not the unselected GNN. A production SLO is not claimed.

Stage timers cover snapshot/scoring HTTP and Kafka processing with fixed
stage/outcome labels and generated histogram bounds. Structured logs carry scoped
correlation without event bodies or credentials. Full OpenTelemetry, drift
collection and deployed Prometheus/Grafana remain unfinished.

```text
mvn -B -ntp -DskipTests test-compile
PASS: shared fixture and actual-network latency harness compile.
python -m pytest ml_service/tests/test_pipeline_benchmark.py -q
PASS: individual quantiles/interval determinism, invalid/degraded sample rejection, explicit opt-in and stale-result refusal.
MULENET_TEST_MODEL_DIR=../artifacts/repro-phase6-sim-temporal python scripts/bench_pipeline.py --allow-synthetic --wsl
PASS: actual ML HTTP and Kafka-to-real-HTTP-SSE measurements under steady/burst traffic; both committed decisions required, no degraded samples dropped. Reports contain outcomes and raw timings.
python scripts/render_readme_metrics.py
python scripts/render_readme_metrics.py --check
PASS: README/current architecture tables derive from actual reports, with distinct scopes and uncertainty.
python scripts/record_tests.py --phase security-python --coverage
PASS: unchanged-source complete Python suite and per-core-file coverage gates, including benchmark regression oracles; deprecation warnings retained.
uv run --frozen --all-groups pre-commit run --all-files
PASS: lint, formatting, strict core typing, generated evidence and hygiene hooks.
```

Failures investigated: the telemetry unit test initially rejected Micrometer's
generated le bucket label, then its alternative decimal formatting. The revised
test allows only the explicit fixed histogram boundaries, compared numerically;
other label keys remain forbidden. These intermediate failures are not passing
acceptance receipts. The final full suite is rerun on the corrected snapshot.
Test JVM startup attempted unsupported dynamic member-accessor attachment; the
documented Mockito reflection accessor is now explicit, alongside the existing
subclass mock maker. Java test-source receipts now include all resource files,
not only Java/properties/SQL suffixes.

The next full-suite attempt found an authenticated Prometheus route returning
not-found: Spring Boot's test defaults had disabled its export registry. The
shared test fixture now explicitly enables metrics observability, with tracing
export disabled. Security policy is unchanged. The subsequent full actual-stack
run passed, including anonymous/analyst rejection, admin scrape success, stage
histogram exposure and absence of fixture account/device identifiers in metrics.
The Surefire shutdown-deadline warning remains in the local log; it is not hidden
or interpreted as a deployment lifecycle certification.

```text
MULENET_TEST_MODEL_DIR=../artifacts/repro-phase6-sim-temporal python scripts/record_maven_tests.py --wsl
PASS: final actual-stack/security/privacy/contract/policy/telemetry assertions; Maven BUILD SUCCESS, unchanged full source/resource snapshot and policy coverage gate.
```

```text
make PYTHON=.tools/runtime/Scripts/python.exe ALLOW_SYNTHETIC=1 JAVA_TEST_FLAGS=--wsl bench
PASS: exact Make target rerun on the final metrics-enabled fixture and corrected source snapshot. reports/latency-pipeline.json includes current JVM/OS context, model/schema/image identities, individual samples and bootstrap intervals; reports/pipeline-bench-tests.json records the passing unchanged-source gate.
python scripts/render_readme_metrics.py
python scripts/render_readme_metrics.py --check
PASS: final README and current architecture tables regenerated from the latest network report. Model-only and network experiments remain explicitly separate workloads.
```

Phase 6 remains unfinished: production collection/dashboards, full distributed
tracing, drift exposure and complete clean-checkout/hosted acceptance are not
declared done. Primary full-network evaluation, frontend migration and the open
security findings also remain. These continuation changes are still local to the
phase branch, not a new main release or a claim that hosted CI has executed.

## Approved Public Website and Vercel Deployment (2026-11-27)

User-approved scope: a new landing page, with an image-first brand sheet and
opening checkpoint, then implementation and deployment. This is not completion
of the investigator-UI migration or the remaining platform phases.

Changed files: isolated `frontend/website/` entry and generated bitmap; pinned,
self-hosted IBM Plex fonts and license notices; `vite.site.config.js`; public
evidence, packaging and receipt scripts; browser tests and separate lint config;
frontend package/lock files; public-site CI job; generated `reports/site-*.json`
and contrast receipts; `docs/PUBLIC_SITE.md` and this decision/execution record.
The legacy app entry and backend code were not modified for this addition.

Copy decisions: technology marks are not customer endorsements; the quote-shaped
section contains identified project principles, not invented customer stories;
the comparison covers research setups, not fabricated commercial prices. The
graph is explicitly illustrative/simulated, not a screenshot of a connected
system. PaySim and account-simulator results remain distinct. No direct watchlist
integration, recovery benefit or production-readiness claim is added.

```text
npm install --save-exact @fontsource/ibm-plex-sans@5.3.0 @fontsource/ibm-plex-mono@5.3.0
npm install --save-dev --save-exact @playwright/test@1.65.1 apca-w3@0.1.9
PASS: project-local pinned installations; npm reported no vulnerabilities at installation time.
npm run build:site
PASS: separate static production build; generated public evidence from repository reports; no app/backend entry included.
node scripts/render-site-evidence.mjs --check
PASS: public evidence is generated, not hand-edited.
npx eslint --config eslint.site.config.js website scripts/*.mjs *.site.config.js tests/site.spec.js
PASS: scoped public-site source, scripts and test lint.
SITE_BROWSER_CHANNEL=msedge npm run test:site
PASS: final generated browser receipt, no skips or unexpected failures; full-page/opening captures across configured viewports.
node scripts/package-site.mjs
PASS: allowlisted static files and build/source hashes recorded in reports/site-build.json; unexpected paths and symlinks fail closed.
node scripts/record-site-checks.mjs
PASS: browser and measured HTML-text contrast gates, source unchanged against manifest; reports/site-acceptance.json.
```

Failures investigated before the final passing run: sandbox DNS/browser-process
restrictions required approved network/test execution; the installed Lucide
version no longer exported its brand icon, so repository links use its generic
code glyph; narrow metric text and two APCA caption pairings required corrections;
the menu test needed a stable locator after its accessible label changed. A
nontransparent image background was replaced through image generation, not hidden.
The narrow layout now exposes the next section without clipping the main graph.
Contrast receipts keep WCAG ratios and APCA separate; raster labels and full
assistive-technology conformance are not certified by these checks.

Vercel commands were executed through the authenticated connector:
`list_teams`, `list_projects`, `create_project`, `create_deployment`,
`get_deployment`, `open_deployments`, and `web_fetch_vercel_url`.
Only the generated public static-file payload was uploaded. The provider assigned
the new project's first deployment to its production target despite the omitted
target; `reports/site-deployment.json` records the observed target and READY
state, rather than calling it preview. Default deployment protection is retained;
access may require the owner's Vercel sign-in. This is not a production deployment
of the fraud platform. Hosted HTTP receipts verify static content and absent API
routes; they are authenticated connector checks, not a hosted-browser or public
unauthenticated availability certification.

```text
node scripts/record-site-deployment.mjs --id dpl_AzgfU2HQtGbGi1baYLGnU4brJk8U --url https://mulenet-public-lrhff299o-anmoliots-projects.vercel.app --state READY --target production
PASS: observed provider metadata and exact static-file manifest recorded.
node scripts/record-site-http.mjs <connector-result-json> <deployment-id>
PASS: expected static resources and security headers; scoring and demo-seeding paths are not hosted.
```

The earlier unfinished phase work is preserved. No claim is made that main was
updated, the full phase acceptance passed, or hosted GitHub Actions ran. The
deployment receipt explicitly identifies local uncommitted source. Security
exceptions, full-network evaluation, operational observability and investigator
workflow integration remain open.

Final public-site refinement: the expanded diagram has an independently
scrollable, keyboard-focusable region at a readable image scale, rather than
shrinking every account label on phones. Build, scoped lint, the complete browser
suite, source-manifest gate and authenticated hosted HTTP checks were rerun.
The latest deployment, file inventory and HTTP outcomes are in the generated
site receipts; the earlier deployment above is superseded, not the current URL.

```text
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
PASS: refreshed reports/npm-audit.json; npm returned no reported vulnerabilities for this lockfile. This does not close platform or container security findings.
node scripts/record-site-deployment.mjs --id dpl_6UuUQivsLE2zL1uHEXv2AcVodmik --url https://mulenet-public-7wuww3iyg-anmoliots-projects.vercel.app --state READY --target production
PASS: final provider-confirmed READY deployment, with source/file hashes and retained access protection.
node scripts/record-site-http.mjs <final-connector-result-json> dpl_6UuUQivsLE2zL1uHEXv2AcVodmik
PASS: final static-resource and absent-API checks, not a deployed authenticated-browser certification.
git diff --check
PASS: no whitespace errors; Git's existing line-ending normalization warnings remain visible.
```

## Investigator Console and Requested Push Checkpoint

The user requested pushing the current code before further implementation. This
checkpoint is not phase completion, production approval or a claim of hosted CI
acceptance. It preserves the unfinished phase work on phase-6-reproducibility;
main is not merged or rewritten.

Replaced the legacy investigator entry/components and fabricated fallback data
with authenticated platform decision, evidence, review, policy, audit and health
views. Identity and roles come from the verified backend session endpoint;
credentials stay in memory, and SSE uses scoped bearer headers rather than query
tokens. The demo profile is visibly simulated. OIDC uses the pinned PKCE client,
but production OIDC browser acceptance is unverified. Observed graph edges are
explicitly not causal GNN explanations or confirmed typologies. Missing and
degraded probabilities are unavailable, not manufactured scores.

Added a tenant-filtered backend/ML drift contract, isolated initial-policy-version
regression coverage, real-stack browser fixtures, client unit receipts and a
non-root/read-only frontend image with explicit CSP origin validation and query
log scrubbing. Removed unused UI dependencies. Added CI definitions for console
checks and actual-stack browser acceptance; those hosted jobs have not run here.
The previously deployed public Vercel site is unchanged by this checkpoint.

Commands and observed outcomes before the push:

```text
.tools/runtime/Scripts/python.exe -m pytest ml_service/tests/test_serving.py -q
PASS: 5 tests; existing export/runtime warnings retained. Tenant drift requires metrics scope.
node node_modules/eslint/bin/eslint.js . (from frontend)
PASS: no lint errors reported for the new console and website sources.
.tools/runtime/Scripts/python.exe scripts/record_frontend_tests.py
PASS: 4 actual Node unit tests; unchanged-source receipt in reports/frontend-unit-tests.json.
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
PASS: npm reported no vulnerabilities for this lockfile; this does not close backend/image findings.
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests PlatformBrowserTest,ReviewPolicyTest --out reports/frontend-java-tests.json
FAIL: real browser acceptance is not green; reports/frontend-platform.json and reports/frontend-browser-tests.json preserve measured outcomes. Desktop review/release/policy and read-only auditor flows pass; mobile login fails in the latest run. Earlier runs exposed WSL loopback reachability and an ambiguous Action label; the bridge and label were corrected before this run.
.tools/runtime/Scripts/python.exe scripts/verify_frontend_image.py --wsl
PASS on the earlier built image: actual non-root/read-only static smoke, headers and invalid CSP-origin rejection. Subsequent graph/layout source refinements are not covered by that historical image receipt; rebuild remains required.
.tools/runtime/Scripts/python.exe -m ruff check ml_service scripts
PASS: all checks passed.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: no findings in its documented limited scope.
git diff --check
PASS: no whitespace errors; line-ending normalization warnings remain.
```

No new recovery, detection-effectiveness or integration claim was added. The old
UI readiness implication is downgraded to explicit incomplete browser acceptance.
Full-network AMLworld, production-scale evaluation, complete tracing/operational
acceptance, licensed Spring patch access and credential revocation remain open.

Final checkpoint verification:

```text
.tools/runtime/Scripts/python.exe scripts/record_tests.py --phase security-python --coverage
PASS: 56 passed, no failed/skipped cases; 91.38% aggregate core coverage, every measured core file above the gate; unchanged source during execution. Existing runtime/export warnings are retained in the run output.
.tools/runtime/Scripts/python.exe -m ruff format --check ml_service scripts
PASS: 80 files already formatted.
.tools/runtime/Scripts/python.exe -m mypy
PASS: no issues in the strict core scope.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py
PASS: regenerated the stale derived README receipt from the existing measured reports; no metric hand edits.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README and architecture tables match report inputs.
docker run --rm -v <workspace>:/repo:ro -v <workspace>/.tools:/reports zricethezav/gitleaks:v8.30.1 git /repo --staged --config /repo/.gitleaks.toml --redact --report-format json --report-path /reports/push-checkpoint-secrets.json
REVIEWED: scanner exited with findings, all in generated source_sha256 maps. Compared current-source digests with LF/CRLF normalization; older ServiceTokens digest matches HEAD and older OpenAPI digests match the pre-drift contract. No credential finding was identified in this staged diff. This is not a clean full-history/security-gate claim.
git ls-files .env artifacts .tools data/raw data/generated data/processed
PASS: no tracked local secret, model, raw-data or runtime files.
git ls-remote --heads origin main phase-6-reproducibility
PASS: the phase branch is not yet present remotely; main remains the existing published security checkpoint. The requested push targets only phase-6-reproducibility, without force or a main merge.
```

## Mobile Login Rate-Limit Regression Follow-up

The initial mobile workflow failure was caused by the intentional shared
five-login-per-minute IP limit: the test suite repeated three role logins and
auditor login across both viewports. This is not evidence of a mobile UI defect.
The test now keeps privileged multi-role mutations on desktop, uses an analyst
case inspection at mobile width, and exercises read-only auditor access at mobile
width. The runner allows exactly the named desktop auditor skip required by that
shared rate limit, and still requires desktop and mobile main-flow passes with no
unexpected failure/skip. The production throttle is unchanged.

The first corrected browser run passed the three executed browser workflows but
exposed two stale Java postconditions: it expected the mobile analyst-reviewed
decision to release and expected two policy increments although mobile performs
no policy write. The test now expects only the desktop supervisor decision to
release, mobile to remain SOFT_HOLD, and one admin policy increment.

Final retest:

```text
node node_modules/eslint/bin/eslint.js . (from frontend)
PASS: no ESLint errors.
node node_modules/vite/bin/vite.js build (from frontend)
PASS: production investigator-console build.
.tools/runtime/Scripts/python.exe scripts/record_frontend_tests.py
PASS: 4 frontend client tests; source unchanged.
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests PlatformBrowserTest,ReviewPolicyTest --out reports/frontend-java-tests.json
PASS: Maven BUILD SUCCESS; 3 Java tests, 0 failures/errors/skips; policy line and branch coverage 100% for the selected policy class. Browser receipt: 3 passed, 1 exact expected skip, 0 unexpected/flaky; desktop privileged review/release/audit/policy workflow and mobile analyst/evidence plus auditor read-only/reload passed; source unchanged. Synthetic fixture only.
```

The generated [frontend-platform receipt](../reports/frontend-platform.json),
[browser results](../reports/frontend-browser-tests.json) and
[Java test receipt](../reports/frontend-java-tests.json) are the evidence. The
old failed runs remain visible in the execution history above; they are
superseded by the later green run. The production five-login/minute limit was
not weakened. This does not validate OIDC against a real identity provider or
complete a full Compose deployment test.

## Full Viewport Coverage and Frontend Vendor Patches

This continuation supersedes the intermediate skip-based browser protocol above.
Dropping mobile privileged actions did not provide complete viewport acceptance.
Both viewport projects again perform analyst notes, supervisor release, audit,
health/degradation and admin policy writes, and both exercise auditor restrictions.
There are no intentional skips. Tests honor a valid server Retry-After before
one explicit resubmission; they do not raise or bypass the production login limit.

Found a separate backend defect: servlet sendError dispatches from the request
guards can enter the deny-by-default error route and hide the original status
behind authentication rejection. Guards now return fixed no-store JSON statuses
directly. The real HTTP fixture submits invalid logins until throttled and asserts
the actual status/header/body before browser acceptance. Unit checks also assert
that the rejection does not initiate error redispatch.

The initial Windows-to-WSL rerun failed with EACCES; Windows loopback forwarding
was also unavailable while the backend was healthy inside WSL. No firewall or
auth policy was weakened. A pinned Linux Node/browser fixture now runs beside
the backend. Native build tooling could not resolve correctly through source
symlinks, so the fixture copies source and requires byte-identical checkout
hashes both before and after its run. Browser evidence still writes to reports/.

Commands already executed in this continuation:

```text
docker build -f frontend/Dockerfile -t mulenet/frontend:local .
FAIL: wrong build context; Nginx files are relative to frontend/. A subsequent attempt also specified the wrong WSL --cd. Neither produced an accepted new image.
docker build -t mulenet/frontend:local frontend
PASS with equivalent WSL frontend-directory build: rebuilt the application; the first image scan found vendor-fixable Alpine advisories, not a clean image.
docker build -t mulenet/frontend:local . (from frontend/, after adding OS_PATCH_EPOCH and apk upgrade --no-cache)
PASS: current vendor BusyBox/OpenSSL/XML/compression packages installed; pinned base retained.
.tools/runtime/Scripts/python.exe scripts/verify_frontend_image.py --wsl
PASS: actual patched image, non-root/read-only, CSP-origin injection rejection, headers and query-log scrubbing; reports/frontend-image.json.
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v <workspace>/reports:/reports -v mulenet-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --quiet --timeout 30m --scanners vuln --format json --output /reports/trivy-frontend.json --exit-code 1 mulenet/frontend:local
PASS: scanner exit 0 and no reported vulnerabilities; image identity matches the patched smoke-tested image. No severity exclusions or vulnerability ignore file.
.tools/runtime/Scripts/python.exe scripts/record_tests.py --phase security-python --coverage
PASS: 57 tests, no failures/skips, unchanged Python source; all measured core files above gate; existing runtime/export warnings retained.
.tools/runtime/Scripts/python.exe -m ruff check ml_service scripts
PASS: all checks passed.
.tools/runtime/Scripts/python.exe -m ruff format --check ml_service scripts
PASS: all Python files formatted.
.tools/runtime/Scripts/python.exe -m mypy
PASS: no issues in strict core scope.
node node_modules/eslint/bin/eslint.js . (from frontend)
PASS: full frontend lint.
bash scripts/prepare_linux_browser.sh
PARTIAL/FAIL: Node archive verified with supplier checksum, locked packages and OS browser dependencies installed; Chromium CDN download timed out and DNS resolution failed. No browser acceptance substituted.
bash scripts/prepare_linux_browser.sh --refresh-source
PASS: matching package/lockfile check and isolated source refresh.
node node_modules/@playwright/test/cli.js install --only-shell chromium (Linux, PLAYWRIGHT_DOWNLOAD_CONNECTION_TIMEOUT=180000)
PASS: pinned Chromium headless shell and FFmpeg installed after bounded retry.
node node_modules/vite/bin/vite.js build (from isolated Linux fixture)
PASS: production build from the copied, source-matched checkout.
```

The frontend aggregate scan check now also requires its scan identity to match
the smoke image; missing, mismatched and vulnerable cases have regression tests.
The frontend CI job scans its actual built image and uploads the raw report.
Hosted CI has not been certified. The aggregate security gate remains failed
for the separately documented backend, ML-image and credential-revocation issues;
passing the frontend scan does not waive them.

```text
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests PlatformBrowserTest,ReviewPolicyTest,SecurityBoundaryTest --out reports/frontend-java-tests.json
PASS on the final same-VM run: Maven BUILD SUCCESS; 7 Java tests, no failures/errors/skips; source unchanged. The real HTTP fixture preserved 429/Retry-After and fixed JSON rejection. Playwright: 4 passed, 0 skipped, 0 unexpected, 0 flaky; both complete mutation workflows and both auditor flows passed. Both fixture and checkout source hashes remained unchanged.
.tools/runtime/Scripts/python.exe scripts/record_frontend_tests.py
PASS: 5 Node unit tests after adding explicit coverage that 429 neither clears identity nor automatically resubmits; unchanged source.
```

The runner now invalidates its old pass receipt at startup and removes the old
browser JSON before launching Playwright. A failed/interrupted run therefore
cannot reuse an earlier green report. Complete Java/platform/browser regression
is being rerun after that final harness freshness change. No hosted deployment
or production identity-provider acceptance is implied by these local tests.

The first broader Java run passed the fresh no-skip browser scenario but failed
the new-tenant policy regression: changePolicy called a tenant lock helper that
also inserted bootstrap policy version one before comparing the submitted
version zero. The API therefore returned a conflict for a valid first save.
Tenant row locking is now separate from policy bootstrap. Explicit policy writes
hold the same row lock, write their own first version and audit event, and still
reject stale writes. Ingestion retains its default-policy bootstrap behavior.
The regression checks the initial read, successful first save, stale conflict,
single policy row and single POLICY_CHANGED event. The complete suite is being
rerun; the earlier failed broader run is not reported as green.

```text
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests PlatformIntegrationTest,PlatformBrowserTest,PrivacyCodecTest,ClientContractTest,SecurityBoundaryTest,ReviewPolicyTest,StageTelemetryTest --out reports/platform-tests.json
PASS after the first-policy-write fix: Maven BUILD SUCCESS; 13 Java tests, no failures/errors/skips; source unchanged. The new-tenant policy test and complete no-skip browser scenario both passed.
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
FAIL on fresh advisory lookup: a newly reported critical cross-spawn advisory was found in the transitive development toolchain. The earlier clean npm receipt was not reused as current evidence.
npm update cross-spawn --ignore-scripts --no-audit --no-fund (from frontend)
PASS: only the transitive cross-spawn lock entry changed, to 7.1.2; application package declarations unchanged. No force upgrade or advisory suppression.
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
PASS after the patch: current npm audit reports no vulnerabilities.
node node_modules/eslint/bin/eslint.js . (from frontend)
PASS with the patched dependency installed.
.tools/runtime/Scripts/python.exe scripts/record_frontend_tests.py
PASS: 5 Node tests with unchanged source.
bash scripts/prepare_linux_browser.sh
PASS on the final unchanged execution: pinned Node version, locked Linux npm installation, headless Chromium and OS dependencies verified. An earlier helper verification failed after the helper was edited during its execution; it was rerun unchanged rather than accepted.
docker build -t mulenet/frontend:local . (from frontend)
PASS: rebuilt from the patched lockfile; vendor package refresh layer retained.
.tools/runtime/Scripts/python.exe scripts/verify_frontend_image.py --wsl
PASS: rebuilt image smoke receipt refreshed.
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v <workspace>/reports:/reports -v mulenet-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --quiet --timeout 30m --scanners vuln --format json --output /reports/trivy-frontend.json --exit-code 1 mulenet/frontend:local
PASS: scan exit 0; no reported vulnerabilities; identity matches the rebuilt smoke-tested image.
.tools/runtime/Scripts/python.exe scripts/security_gate.py
EXPECTED FAIL: frontend scan, npm audit and current Python/platform tests pass; backend/ML vendor findings and historical credential triage still block the aggregate gate. No production approval.
```

The [maintainer advisory](https://github.com/advisories/GHSA-ghv9-86vm-4v8m)
identifies the patched cross-spawn line; the lockfile resolves its newer patch
release. This addresses the finding without treating lack of an observed exploit
as a security waiver. The patched-lockfile browser/security scenario is undergoing
its final independent rerun; the full backend regression above remains valid.

Final patched-lockfile acceptance:

```text
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests PlatformBrowserTest,ReviewPolicyTest,SecurityBoundaryTest --out reports/frontend-java-tests.json
PASS: Maven BUILD SUCCESS; 7 selected Java tests, 0 failures/errors/skips; source unchanged. Playwright receipt: 4 passed, 0 skipped, 0 unexpected, 0 flaky; fixture and checkout hashes unchanged. This supersedes the earlier selected-run receipt and verifies the patched lockfile.
.tools/runtime/Scripts/python.exe scripts/security_gate.py
EXPECTED FAIL: npm audit, frontend image scan, Python tests and full platform tests pass. Backend dependency/image, ML image and historical-secret triage checks remain failed; production_approved=false.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: generated README/architecture tables still match measured report inputs.
git diff --check
PASS: no whitespace errors; existing Git line-ending normalization warnings retained.
```

The current working changes and generated receipts are local, not pushed in this
continuation. No complete phase, hosted CI success or platform deployment is
claimed. Full-network AMLworld, production identity/Compose acceptance, remaining
security findings and complete operational observability remain unfinished.

Final combined regression after the Keycloak scope correction:

```text
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests PlatformIntegrationTest,PlatformBrowserTest,OidcBrowserTest,PrivacyCodecTest,ClientContractTest,SecurityBoundaryTest,ReviewPolicyTest,StageTelemetryTest --out reports/platform-tests.json
PASS: Maven BUILD SUCCESS; 14 Java tests, 0 failures/errors/skips, unchanged Java/config sources. Demo desktop/mobile: 4 browser cases passed, 0 skipped/unexpected/flaky. Real Keycloak/Nginx desktop/mobile: 6 passed, 0 skipped/unexpected/flaky. The run includes actual platform integrations, provider logout, forged-state rejection, password-grant rejection, security boundaries and policy coverage.
.tools/runtime/Scripts/python.exe scripts/record_tests.py --phase security-python --coverage
PASS: 58 Python tests, 0 failures/skips; 91.3835% aggregate recorded coverage and no measured core file below the configured gate; source unchanged.
.tools/runtime/Scripts/python.exe -m ruff check ml_service scripts
PASS: all checks passed.
.tools/runtime/Scripts/python.exe -m ruff format --check ml_service scripts
PASS: 80 files already formatted.
.tools/runtime/Scripts/python.exe -m mypy
PASS: no issues in 13 strict-core source files.
node node_modules/eslint/bin/eslint.js . (frontend)
PASS: full frontend lint.
.tools/runtime/Scripts/python.exe scripts/record_frontend_tests.py
PASS: 6 frontend client unit tests, unchanged source.
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
PASS: npm advisory report has 0 findings.
.tools/runtime/Scripts/python.exe scripts/check_unsafe_paths.py
PASS: 80 Python files checked, no unsafe deserialization findings.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: no findings in the script's retired-path and README-link/claim scope; not a full credential audit.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README metric tables match generated JSON; no performance values hand-edited.
.tools/runtime/Scripts/python.exe scripts/security_gate.py
EXPECTED FAIL, production_approved=false: npm, Python, platform tests, frontend image scan and unsafe-path checks pass. Backend and ML image scans, Dependency-Check and Gitleaks history triage remain failed. Existing provider credential revocation and vendor-fix/approved triage are not demonstrated; no exceptions were added.
git diff --check
PASS: no whitespace errors; Git reports existing line-ending normalization warnings.
```

`reports/platform-tests.json`, `reports/oidc-java-tests.json`,
`reports/frontend-platform.json` and `reports/frontend-oidc.json` are fresh local
receipts. The OIDC fixture uses ephemeral identity users, synthetic payment
events and the Testcontainers backend; this is not a full Compose deployment,
production IdP approval or customer-data test. Existing realms do not receive
the added basic scope automatically.

```text
.tools/runtime/Scripts/python.exe scripts/profile_datasets.py --dataset all
PASS: streamed all three complete authorized local CSVs, validated every row shape and label, and regenerated deterministic reports/profile-*.json profiles. Every profile SHA-256 matches its associated supplier download receipt; no dataset contents or model performance were changed.
```

The data notes link to the generated raw-file inventories; PaySim originator
repetition is measured rather than described as unmeasured. No dataset statistic
was copied into prose; the profiles remain the generated evidence.

## Public-Site Build and Fresh Audit Attempt (2026-12-07)

```text
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
FAIL CLOSED: npm audit could not resolve registry.npmjs.org (ENOTFOUND). reports/npm-audit.json now contains the explicit request error; the aggregate gate consequently marks npm-audit failed. The previous zero-finding receipt is not treated as current. No dependency update was attempted.
node node_modules/eslint/bin/eslint.js . (frontend)
PASS: frontend lint completed.
node scripts/render-site-evidence.mjs --check (frontend)
PASS: generated public-site evidence matches the three measured source reports.
npm run build:site (frontend)
PASS: source-derived site evidence rendered and Vite production build completed.
node node_modules/vite/bin/vite.js preview --config vite.site.config.js --host 127.0.0.1 --port 5174 --strictPort (frontend)
PASS: local preview started and was stopped after the test run.
$env:SITE_BROWSER_CHANNEL='msedge'; node node_modules/@playwright/test/cli.js test --config playwright.site.config.js (frontend)
FAIL ENVIRONMENT: all 20 viewport/test combinations failed before navigation because the Edge process closed its Crashpad pipe at launch. reports/site-browser-tests.json is the fresh failure receipt; no page assertion or accessibility result is inferred from it. The ignored site-browser artifacts retain local error contexts.
```

The current npm advisory state is unknown until the registry is reachable; the
security gate correctly remains failed. The site build and evidence consistency
checks pass, but its separate Playwright browser suite is not green in this
Windows sandbox. The investigator-console demo and real-Keycloak browser suite
passed in the isolated same-VM Linux browser and are separate acceptance paths.

```text
.tools/runtime/Scripts/python.exe scripts/eval_smoke.py --allow-synthetic --out reports/runs/continue-eval-smoke-20261207.json
PASS: fresh temporary CPU training/evaluation completed for both simulated splits; differences=[] against the reviewed golden at its configured tolerance, golden_updated=false. Generated receipt is explicitly synthetic and makes no effectiveness claim.
Get-Command make,uv,node,npm,mvn -ErrorAction SilentlyContinue
ENVIRONMENT LIMIT: Node, npm and Maven are available; GNU Make is absent on this Windows host, so the literal Makefile acceptance command was not run here. Its constituent lint/reproduction commands remain separately verifiable; no Make target is reported as passing.
```

## Local OIDC Through the Serving Image (2026-12-03)

Continued on phase-6-reproducibility without changing main or pushing. Aligned
exact dev/Compose loopback CORS origins, Keycloak callback/logout paths and the
browser-visible issuer allowed by Nginx CSP. Added explicit provider logout;
access-token expiry clears local state without logging the whole provider
session out. No default identity users or installation secrets were introduced.

Added a real Keycloak browser fixture using the actual source-manifest-verified,
non-root, read-only Nginx image, not a Vite proxy in place of that image. The
shared browser driver checks checkout parity, invalidates earlier receipts and
requires all mode-specific flows without skips. OIDC checks cover PKCE, role
authorization, notes/release/policy/audit, read-only auditor behavior, provider
logout, memory-only identity after reload and forged callback-state rejection.
The application password grant is explicitly rejected by Keycloak. Generated
fixture credentials are sent over stdin and redacted from persisted logs.

Failures were investigated rather than waived. The managed profile API returned
200 rather than the fixture's initial expected 204; the fixture now checks 200
and reads the profile permissions back. Subsequent real logins returned 401.
Safe diagnostics confirmed signature algorithm, issuer, audience, tenant, role
and expiry while exposing no token values; the subject was missing. The explicit
default-client-scope list had omitted basic. Added that scope and a configuration
regression test; strict backend subject validation was not relaxed. Existing
realm installations still require explicit authorized migration.

The initial frontend image rebuild also failed during npm DNS interruption with
"Exit handler never called". Added a bounded npm fetch policy and a BuildKit npm
cache, then rebuilt unchanged successfully. That failed build was not reused as
acceptance. Linux browser preparation retained its dependency/DNS warnings; the
final required runtime and browser installation completed.

```text
mvn -DskipTests test-compile (WSL, backend)
PASS: the new fixture compiles; not itself a test acceptance.
docker compose -f docker-compose.yml -f docker-compose.oidc.yml config --quiet
PASS: configuration validation only; no full Compose startup claim.
bash scripts/prepare_linux_browser.sh --refresh-source
PASS: isolated Linux source refresh with matching locked dependencies.
docker build -t mulenet/frontend:local . (WSL, frontend)
PASS after the documented failed network attempt: actual serving image rebuilt.
.tools/runtime/Scripts/python.exe scripts/verify_frontend_image.py --wsl
PASS: non-root/read-only static image smoke, headers and invalid issuer/upstream rejection checks; live proxy behavior is exercised by the separate OIDC fixture.
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v <workspace>/reports:/reports -v mulenet-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --quiet --timeout 30m --scanners vuln --format json --output /reports/trivy-frontend.json --exit-code 1 mulenet/frontend:local
PASS: scanner exit 0, no reported vulnerabilities in the built frontend image; no severity exclusions.
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests OidcBrowserTest,ReviewPolicyTest --out reports/oidc-java-tests.json
PASS after the documented fixture/profile/subject corrections: BUILD SUCCESS; 3 Java tests, 0 failures/errors/skips. Browser receipt: 6 passed, 0 skipped/unexpected/flaky, manifest/CSP verified, fixture and checkout unchanged.
.tools/runtime/Scripts/python.exe scripts/record_tests.py --phase security-python --coverage
PASS: 58 Python tests, 0 failures/skips; source unchanged, no measured core file below the coverage gate.
.tools/runtime/Scripts/python.exe -m ruff check ml_service scripts
PASS: all checks passed.
.tools/runtime/Scripts/python.exe -m ruff format --check ml_service scripts
PASS: 80 files already formatted.
.tools/runtime/Scripts/python.exe -m mypy
PASS: no issues in strict core scope.
node node_modules/eslint/bin/eslint.js . (frontend)
PASS: full frontend lint.
.tools/runtime/Scripts/python.exe scripts/record_frontend_tests.py
PASS: 6 Node unit tests; source unchanged.
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
PASS: fresh npm advisory lookup reports no vulnerabilities.
```

Reviewed actual desktop/mobile OIDC case screenshots. The final combined
Java/demo/OIDC regression below passed after the identity configuration
correction; its fresh receipt supersedes narrower interim runs.
No new fraud-effectiveness or latency measurement, hosted CI success, full
Compose startup, production identity deployment or Vercel redeployment is
claimed. Aggregate backend/ML/vendor and credential-revocation blockers remain.

## Vercel Public-Site Verification (2026-12-07)

The existing `mulenet-public` project already has a production deployment. Its
served `index.html` references the same content-hashed JS/CSS files as the
current local build, and the authenticated production fetch of `/evidence.json`
matched `frontend/dist-site/evidence.json` exactly. The Vercel project reports
SSO protection enabled for the `vercel.app` aliases. Protection was left intact;
unauthenticated public viewing remains gated, and no new deployment was needed.

```text
npm run build:site (frontend)
PASS: generated evidence from the three measured source reports; Vite production build completed and emitted the exact asset filenames referenced by production HTML.
Vercel get_project/get_deployment (project mulenet-public)
PASS: production target state READY; aliases observed. Project-level SSO protection is enabled.
Vercel authenticated fetch of deployment index.html and /evidence.json
PASS: HTTP 200; deployed evidence JSON exactly matches the local generated file; HTML asset hashes match the local production build. This is authenticated verification, not public-access verification.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports.
git diff --check
PASS: exit 0; Git emitted only the repository's existing line-ending conversion notices.
```

## Full-Suite Feature Index and Rotation Attestation (2026-12-07)

Kept the as-of feature definitions while removing repeated whole-window scans:
hop flow now sums adjacency lists reached by bounded BFS, sharing degrees use
per-window identifier-to-owner indexes, and clustering is computed once per
window graph. Feature parity passed; no full AMLworld performance claim is made.

The repository owner confirmed the historical Render provider credential was
rotated. The triage script now accepts only its exact historical fingerprint
with the explicit dated attestation in `SECURITY_EXCEPTIONS.md`; altered/new
findings still block. This is operator attestation, not independent provider
API evidence. The triage receipt hashes the raw report and the aggregate gate
checks that binding. This run reused the existing redacted full-history scan;
Gitleaks, Docker and WSL were unavailable here, so no fresh history scan is
claimed.

```text
.tools/runtime/Scripts/python.exe -m pytest ml_service/tests/test_features_parity.py -q
PASS: 7 tests, 0 failures; offline/online feature parity and graph feature boundaries.
.tools/runtime/Scripts/python.exe scripts/record_tests.py --phase security-python --coverage
PASS: 60 tests, 0 failures/skips; core coverage 91.59%; source_unchanged_during_run=true.
.tools/runtime/Scripts/python.exe scripts/eval_smoke.py --allow-synthetic --out reports/runs/feature-index-eval-smoke-20261207.json
PASS: differences=[], golden_updated=false; report remains explicitly synthetic.
.tools/runtime/Scripts/python.exe -m ruff check ml_service scripts
PASS: all checks passed.
.tools/runtime/Scripts/python.exe -m ruff format --check ml_service scripts
PASS: 80 files already formatted.
.tools/runtime/Scripts/python.exe -m mypy
PASS: no issues in strict core scope.
.tools/runtime/Scripts/python.exe scripts/check_unsafe_paths.py
PASS: 80 files checked; no unsafe deserialization paths.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: no findings in the script's documented scope.
.tools/runtime/Scripts/python.exe scripts/triage_secrets.py
PASS: 36 findings, 0 untriaged; exact Render credential is operator-attested as rotated, and the triage receipt is SHA-256-bound to the stored raw scan report.
.tools/runtime/Scripts/python.exe scripts/security_gate.py
FAIL CLOSED: triage/input hash binding passes. Dependency-Check, npm audit, backend Trivy and ML Trivy remain failed; the aggregate report keeps production_approved=false.
wsl.exe bash -lc 'command -v make && make --version | head -n 1'
FAIL ENVIRONMENT: WSL/E_ACCESSDENIED; GNU Make cannot be run on this host.
mvn -B -q -Dmaven.repo.local=backend/target/m2-enterprise-check -Dspring-framework.version=6.2.20 -DskipTests -f backend/pom.xml dependency:tree -Dincludes=org.springframework:spring-webmvc
FAIL ENVIRONMENT: Maven attempted to write its default cache under the protected user profile and was denied by the sandbox; no patched Spring version was resolved.
```

The local environment also cannot read the configured user-profile Maven
settings. No Maven password was printed or copied. The Spring patch remains
unverified until a workspace-visible local settings path is available and the
patched dependency, Java tests and fresh image scan all pass.

## Acceptance Gate Refresh (2026-12-07)

Rechecked secret-triage binding and the aggregate gate after the operator's
rotation confirmation. A fresh npm audit still cannot reach registry DNS; the
offline npm command returns an empty advisory response, and the local cache has
no audit endpoint/advisory entries, so that response is not accepted as a clean
scan. No fresh image scan could be produced because Docker and Trivy are
unavailable. The Dependency-Check Maven plugin is declared but its report was
not refreshed. No Maven settings file is visible at the standard workspace or
user-profile path to verify the licensed Spring repository.

```text
.tools/runtime/Scripts/python.exe -m pytest ml_service/tests/test_security_tools.py -q
PASS: 9 tests; exact operator attestation and raw-report digest binding enforced.
.tools/runtime/Scripts/python.exe scripts/triage_secrets.py
PASS: 36 historical findings, 0 untriaged; Render rotation is operator-attested.
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
FAIL: npm audit exit 1; https://registry.npmjs.org audit endpoint DNS unavailable (ENOTFOUND).
npm audit --offline --json (frontend)
NOT ACCEPTED: empty zero-vulnerability response with 305 lockfile dependencies; npm cache has no audit/advisory entry.
.tools/runtime/Scripts/python.exe scripts/security_gate.py
FAIL CLOSED: dependency-check, npm audit, backend Trivy and ML Trivy failed; all other listed local checks passed; production_approved=false.
Get-Command make,gmake,mingw32-make,uv,docker,trivy,gitleaks -ErrorAction SilentlyContinue
UNAVAILABLE: no command found on PATH. WSL make invocation remains blocked by Wsl/E_ACCESSDENIED.
Test-Path .tools/maven-settings.local.xml; Test-Path ($env:USERPROFILE + '\.m2\settings.xml')
False; False. No Maven settings contents or credentials were read.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match the generated JSON reports.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: no findings in the script's documented retired-path and README-claim scope.
git diff --check
PASS: exit 0; only existing Git line-ending conversion notices.
```

The full-network AMLworld path is still bounded by the reference snapshot
engine and has no trained full-network model or performance report. The
existing cohort receipts are diagnostics only. These unresolved acceptance
items keep the definition of done open; no phase completion or production
approval is claimed.

## Hosted CI Diagnosis and Regression Repairs (2026-12-07)

Inspected the hosted verification/security runs for the already-pushed branch
checkpoint `024f3c8`. The public-site, investigator-console and Windows Python
jobs passed. Linux Python tests passed but the smoke golden comparison failed
on calibrated Brier/ECE floating-point differences. The Java integration step
produced no test cases; its existing artifact hid the Maven failure diagnostic.
Hosted Python and npm advisory steps passed, while full-history secret triage
still blocked on unclassified findings. These runs predate this worktree's
changes and do not establish current-branch CI acceptance.

Limited the smoke comparator overrides to Brier/ECE; ranking, threshold, label
and structure comparisons retain the strict default. Secret triage now reports
only rule/path/line/commit/fingerprint metadata for untriaged entries, never
secret values. Maven test receipts now capture filtered, credential-redacted
failure lines when no tests run. The CI reports must be rerun after this
checkpoint is published; no golden was regenerated.

```text
.tools/runtime/Scripts/python.exe -m pytest ml_service/tests/test_reproducibility.py::test_cross_platform_tolerance_is_limited_to_calibration_metrics ml_service/tests/test_platform_tools.py::test_maven_failure_diagnostics_are_filtered_and_redacted ml_service/tests/test_security_tools.py::test_untriaged_summary_contains_only_nonsecret_finding_metadata ml_service/tests/test_security_tools.py::test_gitleaks_gate_requires_operator_rotation_attestation -q
PASS: 4 tests, 0 failures.
.tools/runtime/Scripts/python.exe scripts/record_tests.py --phase security-python --coverage
PASS: 63 passed, 0 failed/skipped; core coverage 91.59%; source unchanged during run.
.tools/runtime/Scripts/python.exe scripts/eval_smoke.py --allow-synthetic --out reports/runs/ci-tolerance-eval-smoke-20261207.json
PASS: differences=[], golden_updated=false; report provenance remains synthetic.
.tools/runtime/Scripts/python.exe -m ruff check ml_service scripts
PASS: all checks passed.
.tools/runtime/Scripts/python.exe -m ruff format --check ml_service scripts
PASS: 80 files already formatted.
.tools/runtime/Scripts/python.exe -m mypy
PASS: strict core type check, 13 files.
.tools/runtime/Scripts/python.exe scripts/check_unsafe_paths.py
PASS: 80 files checked; no findings.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: no findings in the script's documented scope.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match generated JSON reports.
.tools/runtime/Scripts/python.exe scripts/security_gate.py
FAIL CLOSED: Dependency-Check, npm audit, backend Trivy and ML Trivy remain failed; production_approved=false.
git diff --check
PASS: exit 0; only existing Git line-ending conversion notices.
```

The smoke tolerance report is [here](../reports/runs/ci-tolerance-eval-smoke-20261207.json). This was local Windows verification only; the new tolerances, safe Gitleaks metadata and Maven diagnostics are not yet confirmed by hosted CI. Full-network AMLworld, clean-checkout Make acceptance, licensed Spring resolution and a green security gate remain open.

## Continuation: Data, Reproduction and Deployment Check (2026-12-07)

The local raw inputs are present and remain ignored by Git. Their supplier
receipts identify simulated AMLworld (CDLA-Sharing-1.0) and PaySim
(CC-BY-SA-4.0) data; the complete input hashes match the receipts. A full-file
PaySim temporal experiment trained only on TRAIN, calibrated/selected its
threshold on VAL, and evaluated the held-out TEST rows. It is transaction-level
simulation evidence, not graph topology or account-detection validation. The
post-transfer model is separately labelled diagnostic and is not deployable.
The report carries stratified 1,000-resample intervals and the row-dependence
limitation. The README table was expanded only through its report renderer.

The full-network AMLworld execution still refuses explicitly: its reference
snapshot trainer is not implemented for the complete connected network. Existing
small-component cohort reports remain non-estimable diagnostics, not substitute
performance results. No AMLworld AUC or operational metric was generated.

This continuation also fixed the Windows Maven runner to invoke `.cmd` through
`cmd.exe`, reject shell metacharacters in test selectors, and retain safe network
denial diagnostics. The browser source manifest now resolves from its module
location, so it works both from the frontend directory and repository root.

```text
.tools/runtime/Scripts/python.exe scripts/reproduce.py data --dataset amlworld --run-id amlworld-input-verify-20261207
PASS: both HI-Small and LI-Small source/metadata hashes verified; receipt at reports/runs/amlworld-input-verify-20261207.
.tools/runtime/Scripts/python.exe scripts/reproduce.py train --dataset amlworld --run-id amlworld-full-network-20261207 --epochs 1
FAIL CLOSED: Full-network AMLworld training/evaluation is not implemented; cohort diagnostics are not a replacement benchmark.
.tools/runtime/Scripts/python.exe scripts/reproduce.py train --dataset paysim --run-id paysim-temporal-full-20261207
PASS: full supplied PaySim file, temporal split; generated reports/metrics-paysim-temporal.json and immutable model artifacts. Data provenance is synthetic.
.tools/runtime/Scripts/python.exe scripts/aggregate_reports.py
PASS: assembled report JSON; production_approved=false and primary AMLworld non-estimability retained.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py
PASS: rendered README tables and reports/readme-metrics.json from metric reports.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README measurements match their JSON inputs.
.tools/runtime/Scripts/python.exe -m pytest ml_service/tests/test_reproducibility.py -q
PASS: 5 tests, 0 failures after extending generated README metric columns.
node --test frontend/tests/platform-client.test.mjs
PASS: 6 tests, 0 failures after making the manifest paths independent of process cwd.
npm --prefix frontend run lint
PASS: ESLint.
npm --prefix frontend run build
PASS: Vite investigator-console production build and source manifest.
npm --prefix frontend run build:site
PASS: public-site evidence generation and production build.
.tools/runtime/Scripts/python.exe scripts/record_tests.py --phase security-python --coverage
PASS: 65 passed, 0 failed/skipped; core coverage 91.59%; source unchanged during run.
.tools/runtime/Scripts/python.exe -m ruff check ml_service scripts
PASS: all checks passed.
.tools/runtime/Scripts/python.exe -m ruff format --check ml_service scripts
PASS: 80 Python files formatted.
.tools/runtime/Scripts/python.exe -m mypy
PASS: 13 source files, no issues.
.tools/runtime/Scripts/python.exe scripts/check_unsafe_paths.py
PASS: 80 source files checked; no findings in the declared scope.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: no findings in the declared scope.
.tools/runtime/Scripts/python.exe scripts/verify_data_foundation.py
PASS: feature-foundation checks; deterministic generator and 1,000-point parity; this is not model evaluation.
$env:JAVA_HOME='C:\Program Files\Java\jdk-25'; .tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --tests PlatformIntegrationTest,PrivacyCodecTest,ClientContractTest,SecurityBoundaryTest,ReviewPolicyTest,StageTelemetryTest,OidcBrowserTest,PlatformBrowserTest --out reports/platform-tests.json
FAIL ENVIRONMENT: Maven test phase not executed; filtered report diagnostic is "Network access is denied." No tests were counted as passing.
.tools/runtime/Scripts/python.exe scripts/security_gate.py
FAIL CLOSED: dependency-check, npm audit, Java platform tests, backend Trivy and ML Trivy failed; Python, frontend Trivy, local triage and unsafe-path receipts passed; production_approved=false.
GitHub create-tree API for phase-6-reproducibility
DENIED: HTTP 403 Resource not accessible by integration; no remote branch or commit changed.
Vercel production fetch: https://mulenet-public-7wuww3iyg-anmoliots-projects.vercel.app/
PASS: existing production deployment READY; authenticated fetch returned HTTP 200. Built public-site JS/CSS asset names match the live deployment; no new production release was created.
```

GNU Make is absent and the WSL invocation remains denied, so the clean-checkout
Make acceptance is not claimed. The local sandbox also blocks Maven registry
network access; reported licensed repository access cannot be verified from this
runtime. GitHub publication remains blocked by integration write permissions and
local Git DNS restrictions. The full AMLworld evaluation and green security gate
are still open. No benchmark raw data was added to Git, and no production
approval is inferred from the static-site deployment.

## Continuation: Public Runtime and Complete-Network Split Audit (2026-12-08)

The owner clarified that licensed Spring access is not available. ADR-032 changes
the baseline explicitly to publicly published Spring Boot and its managed runtime;
this is not an unlicensed backport or a claim of Boot 3 compatibility. The existing
strict Jackson wire contract is retained through Boot's temporary compatibility
module. Real-stack verification found both a renamed configuration namespace and
the manually constructed HTTP client's default mapper; these are corrected, with
an actual-transport snapshot/generated-client regression test. Kafka is moved to
Apache's supported public release and its documented broker JDK mitigation is
set explicitly. See ADR-033 and the vendor links there.

The shared AMLworld CSV loader now has a streaming entry point. Full-file
HI-Small/LI-Small topology and split audits match the reference split counts in
tests. Both fixed entity splits are not estimable; temporal class balance alone
does not establish a model result. Performance remains null, and the complete
temporal feature/model engine is still open. No raw edges were sampled or data
committed. See [HI-Small](../reports/amlworld-full-network-HI-Small.json) and
[LI-Small](../reports/amlworld-full-network-LI-Small.json).

```text
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
PASS: registry accessible, locked frontend tree reports zero vulnerabilities after minimatch update.
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
PASS: patched tree installed after network-enabled retry; the interrupted sandbox install was not counted as success.
npm --prefix frontend run lint
PASS: ESLint.
npm --prefix frontend run build
PASS: production console and source manifest.
npm --prefix frontend run build:site
PASS: generated evidence and public-site build.
.tools/runtime/Scripts/python.exe scripts/record_frontend_tests.py
PASS: six cases; source unchanged.
.tools/runtime/Scripts/python.exe -m pytest ml_service/tests/test_security_tools.py ml_service/tests/test_platform_tools.py -q
PASS: 21 cases including path-limited checksum verification and derived-receipt parent hashing.
.tools/runtime/Scripts/python.exe scripts/audit_amlworld_network.py --variant HI-Small
PASS: complete verified file audited; performance=null, entity not estimable, temporal features/models pending.
.tools/runtime/Scripts/python.exe scripts/audit_amlworld_network.py --variant LI-Small
PASS: complete verified file audited; performance=null, entity not estimable, temporal features/models pending.
wsl --user root --exec make --dry-run lint up down
PASS: GNU Make parses the new combined lint and Compose targets. This is NOT clean-checkout acceptance.
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --tests ClientContractTest,PrivacyCodecTest,ReviewPolicyTest,SecurityBoundaryTest,StageTelemetryTest --out reports/java-unit-tests.json
PASS with JAVA_HOME pointing to the installed JDK: 11 Java cases, no skips; policy coverage gate passed.
wsl --user root --exec env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet /root/mulenet-verification-runtime/bin/python scripts/record_tests.py --phase security-python --coverage
PASS from the repository cwd: 73 tests, no failures/skips, core coverage 91.98%; source unchanged.
wsl --user root --exec mvn -B -ntp cyclonedx:makeAggregateBom dependency-check:check
PASS from backend cwd: generated SBOM and refreshed report; no vulnerable dependencies reported. OSS Index coverage is unavailable without its separate credentials and was explicitly reported by the scanner; this is not universal advisory coverage.
docker build -f backend/Dockerfile -t mulenet/backend:local .
PASS after retrying a Docker extraction-cache failure with fresh layers and then rebuilding the tested transport fix.
docker build -f ml_service/Dockerfile -t mulenet/ml:local .
PASS: current source and refreshed OS layer.
docker build --build-arg OS_PATCH_EPOCH=2026-12-08 -t mulenet/frontend:local frontend
PASS: patched lockfile/current-source investigator image.
Trivy 0.76.2 image --scanners vuln --format json --exit-code 1 mulenet/backend:local
PASS: final current-source image has no reported vulnerabilities in scanned scope.
Trivy 0.76.2 image --scanners vuln --format json --exit-code 1 mulenet/frontend:local
PASS: rebuilt Nginx image has no reported vulnerabilities in scanned scope.
Trivy 0.76.2 image --scanners vuln --format json --exit-code 1 mulenet/ml:local
FAIL CLOSED: vendor-unfixed distribution findings remain; no severity filters or blanket exclusions.
Full real-stack Java/browser run before the Nginx rebuild
FAIL: 14 passed, one OIDC image-manifest failure. Backend healthy scoring, replay/idempotency, DLQ, degradation/review and complete demo browser cases passed; this partial outcome is not a passing full suite. Complete rerun is in progress.
Security workflow parse check with yaml.safe_load
PASS: independent backend advisory and backend/ML image jobs present; this does not mean hosted jobs executed.
.tools/runtime/Scripts/python.exe scripts/check_unsafe_paths.py
PASS: 82 files checked, no unsafe deserialization findings.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: retired-path/link/claim scope.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: generated metric blocks match JSON inputs; no model-performance number edited manually.
git diff --check
PASS: no whitespace errors; only Git line-ending conversion notices.
```

The first interrupted Linux install was not reusable: a numeric package was
incomplete. A fresh frozen native-Linux environment was import-verified instead;
no dependency fallback was added. Git provenance is enabled only for this exact
checkout via process-local settings, not a global wildcard. A broad directory
secret scan was stopped because it included intentionally ignored installations
and datasets; the staged Git-source scan is used before publication and the
full-history scan remains mandatory. Its checksum findings require actual source
blob verification, including browser receipts, not acceptance of arbitrary hashes.

Current limitations remain full-network temporal model execution, clean-checkout
Make acceptance, current complete browser/stack acceptance, ML vendor advisories,
and hosted CI. This checkpoint is not completion or production approval.

### Final Local Rerun Results

The prior partial suite is superseded by the complete passing run below. The
old paid-patch blocker is removed by the documented public-version migration;
it is not being suppressed. Source-matching Nginx was rebuilt before rerunning
OIDC. The test recorder now derives browser-specific Java receipts from actual
parent cases with a parent receipt hash, never by inventing a second run.

```text
record_maven_tests.py --wsl --tests ClientContractTest,PrivacyCodecTest,ReviewPolicyTest,SecurityBoundaryTest,StageTelemetryTest,OidcBrowserTest,PlatformBrowserTest,PlatformIntegrationTest --out reports/platform-tests.json
PASS: 15 cases, zero failures/skips; policy line/branch coverage passed and source unchanged. Real Keycloak browser: six cases; demo browser: four cases; no skipped or flaky browser tests.
/root/mulenet-verification-runtime/bin/python scripts/record_tests.py --phase security-python --coverage
PASS with process-local exact-checkout Git trust: 75 tests, zero failures/skips; core coverage 91.98%; source unchanged.
.tools/runtime/Scripts/python.exe scripts/verify_frontend_image.py --wsl
PASS: rebuilt image is non-root/read-only, drops capabilities, rejects invalid CSP/upstream origins and scrubs query logs; identity matches the clean frontend Trivy report.
.tools/runtime/Scripts/python.exe -m pytest ml_service/tests/test_reproducibility.py -q
PASS: seven cases, including complete Make target list, explicit synthetic opt-in and dirty-checkout refusal.
.tools/runtime/Scripts/python.exe scripts/accept_clean_checkout.py --dataset sim --run-id dirty-refusal-check --epochs 2 --allow-synthetic
EXPECTED REFUSAL: dirty initial checkout rejected before Make execution; no acceptance pass claimed.
/root/mulenet-verification-runtime/bin/python scripts/eval_smoke.py --allow-synthetic --out reports/runs/linux-public-runtime-eval-smoke-20261208.json
FAIL: native-Linux entity GNN ranking/calibration differences exceed the existing Windows-authored golden tolerances. Golden unchanged; no ranking tolerance widened. This is an open cross-platform retraining regression, not an AMLworld performance result.
.tools/runtime/Scripts/python.exe scripts/security_gate.py
FAIL CLOSED: backend dependency, npm, platform, Python, backend image, frontend image and unsafe-path checks pass; ML image findings remain. The secret-history input still precedes the new publication commit and must be refreshed before push.
Vercel authenticated fetch of the existing mulenet-public production deployment
PASS: HTTP 200, existing deployment READY. Protection unchanged; no new production deployment created and no backend production readiness claimed.
```

Remaining: fresh clean-clone Make execution, fresh history triage and publication,
the failed cross-platform retraining smoke, complete-network temporal model
execution, ML distribution advisories and hosted CI acceptance. Local passing
stack/UI results do not waive any of those requirements.

### Clean-Clone Acceptance and History Review

```text
Isolated native-Linux clone of 40bc454da284b3808a7addacfb52dac4f127c627:
python scripts/accept_clean_checkout.py --dataset sim --run-id clean-40bc454da284 --epochs 2 --allow-synthetic
PASS: make setup data train eval bench test lint; exit_code=0, initial_git_clean=true, source_unchanged=true. Fresh frozen environment and candidates; actual Testcontainers benchmark/tests. Scope is explicitly synthetic reference reproduction, not AMLworld effectiveness or security approval.
```

Generated [acceptance receipt](../reports/clean-checkout.json) and
[run JSONs](../reports/runs/clean-40bc454da284/) were copied unchanged from that
clone. The complete command log remains ignored under .tools. Benchmark output
is run-isolated so a reproduction does not silently replace published README
inputs. A failed first clone attempt was caused by Git's Windows-mounted
ownership check; the retry used only exact process-local source/.git trust,
not a global wildcard or reuse of a dirty checkout.

The new full-history scan reported findings rather than silently returning
clean. Path normalization and real ancestor-blob matches resolve supported
source-digest false positives. The only manually reviewed metadata dispositions
are the exact two historical, unreproducible OpenAPI digest fingerprints
documented in SECURITY_EXCEPTIONS.md and ADR-035; they grant no old test credit.
New/changed hashes are not accepted by that exception. After the tested triage
changes, the generated history review has no untriaged findings. The ML image
and cross-platform retraining smoke remain open; no production approval follows.

### Publication Checkpoint (2026-12-09)

```text
record_tests.py --phase security-python --coverage (frozen native-Linux runtime, exact-checkout Git trust)
PASS: 77 tests, no failures/skips, core coverage 91.98%; final triage source unchanged during the run.
scripts/triage_secrets.py against the refreshed full-history Gitleaks JSON
PASS: no untriaged findings; raw findings remain visible, including exact reviewed historical metadata and operator-attested credential rotation.
Native-Linux eval_smoke.py repeated to reports/runs/linux-public-runtime-eval-smoke-repeat-20261208.json
FAIL against Windows golden, golden_updated=false. Canonical comparison of both Linux measurement objects is bit-identical; the cross-platform GNN difference remains an open gate, not within-platform nondeterminism demonstrated by these two runs.
Promote reports/runs/clean-40bc454da284/latency-pipeline.json and its matching pipeline-bench-tests.json from the verified clean clone
PASS: generated bytes copied unchanged; raw timing ledger retained locally. No metric edited.
scripts/render_readme_metrics.py followed by --check
PASS: README, architecture latency table and metric manifest regenerated from measured JSON.
ruff check and ruff format --check ml_service scripts
PASS: no findings; 83 source files formatted.
scripts/security_gate.py
FAIL CLOSED: only trivy-ml.json fails the local aggregate. No production approval; hosted CI and the cross-platform smoke remain separate acceptance requirements.
```

## Phase 6 Continuation: Platform-Bound Retraining References

Changed `scripts/eval_smoke.py`, added `scripts/record_smoke_golden.py`, expanded
`ml_service/tests/test_reproducibility.py`, retained generated collection and
comparison receipts under `reports/runs`, and documented ADR-036 and the
reference-review procedure in RUNBOOK.md. The legacy reference is unchanged.
Removed the Brier/ECE tolerance overrides; every metric now uses the strict
default within its explicitly measured platform/runtime. Cross-platform
numerical equivalence is not claimed. Execution identifiers and environment
metadata are deliberately outside the deterministic measurement object.

Commands and outcomes (Windows interpreter below; Linux uses the existing
native pinned `/root/mulenet-verification-runtime/bin/python` from the checkout):

```text
python -m pytest ml_service/tests/test_reproducibility.py -q
PASS on Windows and Linux: comparison, calibration-drift rejection, distinct-run, exact-measurement, environment, recipe, digest, path and status checks.
python scripts/eval_smoke.py --allow-synthetic --record-only --out reports/runs/windows-reference-a-20261209.json
python scripts/eval_smoke.py --allow-synthetic --record-only --out reports/runs/windows-reference-b-20261209.json
python scripts/eval_smoke.py --allow-synthetic --record-only --out reports/runs/linux-reference-a-20261209.json
python scripts/eval_smoke.py --allow-synthetic --record-only --out reports/runs/linux-reference-b-20261209.json
COLLECTED, NOT ACCEPTED: each report explicitly has passed=false and comparison_status=recorded_not_compared; independent UUIDs, unchanged-source hashes and exact runtimes recorded.
python scripts/record_smoke_golden.py reports/runs/windows-reference-a-20261209.json reports/runs/windows-reference-b-20261209.json
python scripts/record_smoke_golden.py reports/runs/linux-reference-a-20261209.json reports/runs/linux-reference-b-20261209.json
GENERATED: both pairs have bit-identical complete measurement objects. Reference generation gives no acceptance credit and binds retained report digests.
python scripts/eval_smoke.py --allow-synthetic --out reports/runs/windows-platform-eval-smoke-20261209.json
python scripts/eval_smoke.py --allow-synthetic --out reports/runs/linux-platform-eval-smoke-20261209.json
PASS: fresh additional training/evaluation, comparison_status=compared, differences=[], golden_updated=false, source unchanged. Legacy differences remain in both reports for diagnosis.
python scripts/record_tests.py --phase security-python --coverage
INITIAL LOCAL INVOCATION FAILED: WSL Git refused the Windows-owned checkout during artifact provenance recording; no application fallback was introduced.
env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet /root/mulenet-verification-runtime/bin/python scripts/record_tests.py --phase security-python --coverage
PASS: complete suite, no failures/skips, unchanged source and every core module above the coverage gate; exact measured counts/coverage are in reports/security-python-tests.json. Trust is process-local to this exact checkout, not a global wildcard.
python -m ruff check ml_service scripts
python -m ruff format --check ml_service scripts
python -m mypy
PASS: source lint/format and strict core typing. An initial test-file formatting failure was corrected before the final suite.
python scripts/render_readme_metrics.py --check
python scripts/check_repo_hygiene.py
PASS: generated tables match their measured inputs and hygiene checks pass.
```

Hosted checks for the preceding publication are visible in the
[Verification run](https://github.com/anmoliot/MuleNet/actions/runs/48314665148):
real-stack integration, investigator/Keycloak browsers, latency benchmark,
Windows Python and both frontend jobs passed; Linux failed against the legacy
Windows reference, matching the retained Linux measurements. These are not
hosted acceptance of the new comparison implementation. The separate
[Security run](https://github.com/anmoliot/MuleNet/actions/runs/48314665331)
passed source/dependency and backend-image jobs; ML image scanning failed.
The aggregate security gate, full-network AMLworld model evaluation and full
Compose/deployment acceptance remain open. No production approval is implied.

Publication follow-up: full-history Gitleaks was rerun through the new source
commit, followed by `scripts/triage_secrets.py`; the generated history/triage
receipts retain no untriaged findings. `scripts/check_unsafe_paths.py` passed.
`scripts/security_gate.py` remains failed solely on the ML image findings.
The generated [Ubuntu candidate scan](../reports/runs/trivy-ubuntu-candidate-20261209.json)
also found unresolved packages; no runtime migration, waiver or green-security
claim is made from that experiment. Public Wolfi base-image downloads failed
with HTTP 403 on the original request and one identical retry; no authentication
or signature checks were bypassed.

The source commit for clean-clone acceptance remains in branch history. The
follow-up commits retain generated acceptance evidence and checksum-triage fixes;
they do not rewrite the tested source commit or imply that remaining benchmark,
security or production requirements are complete.

The pre-publication history refresh scanned the current code/evidence commits.
`scripts/triage_secrets.py` completed with no untriaged findings; the raw scan
still includes the individually classified findings. Re-running
`scripts/security_gate.py` leaves only the ML-image advisory check failed.
This is a failed release gate, not a scanner exclusion or production approval.

## Local Live Website Request: 2026-12-10

This entry covers the later request to run all services, not resumption or
completion of the paused full-project goal. Existing code/evidence changes were
preserved and have not been committed or pushed by this launch operation.

Started the real investigator console, backend, ML service, Kafka, Postgres,
Redis and Keycloak. The migration job completed successfully. The local-only
override `.tools/live-compose.yml` explicitly uses the verified, evaluated
`artifacts/drift-registry`, retains its synthetic provenance, adds restart
policies, and uses a separate identity-data volume without altering the older
Keycloak volume. Existing installation secrets were not overwritten or printed.

WSL initially stopped after the launch client exited, taking the services down.
A hidden Windows-launched WSL keep-alive was then started and verified alive;
the subsequent service checks remain running. Microsoft documents that systemd
services alone do not keep a WSL instance alive:
https://learn.microsoft.com/windows/wsl/systemd.
Local launcher ownership and Compose files are recorded privately in
`.tools/live-runtime.json`.

```text
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker compose -f docker-compose.yml -f docker-compose.oidc.yml -f .tools/live-compose.yml up --detach --no-build --wait --wait-timeout 240
PASS after the keep-alive/restart correction: running states, completed migration and loopback-only bindings are recorded in reports/live-local-services.json. ML, Kafka, Redis and Postgres have no published host ports.
Start-Process wsl.exe --user root --exec sleep infinity (PowerShell ArgumentList, WindowStyle Hidden)
PASS: hidden keep-alive ownership verified outside the restricted process view; no system-wide WSL configuration or firewall was changed.
/root/mulenet-verification-runtime/bin/python .tools/configure-live-users.py
PASS: local analyst/supervisor/admin/auditor identities and admin-only tenant attributes verified; generated passwords remain in .env, not the report. Existing identities are not silently reset.
node .tools/verify-live-website.mjs
INITIAL CHECK FAILED: the probe treated the API's stored JSON string as an object. Inspection confirmed healthy tabular-graph decisions; the probe was corrected to use frontend/src/platform/client.mjs decisionRecord, the application's actual parser.
SUBSEQUENT MULTI-TIMESTAMP CHECK FAILED: not every newly accepted transaction yielded its expected decisions before the check deadline. This run does not certify cross-partition event ordering; that observation remains open for investigation rather than being called resolved.
PASS for the explicitly declared same-timestamp synthetic fixture: real PKCE login, accepted ingestion, matching new transaction IDs, healthy ML decisions, authenticated event stream, visible decision detail/evidence graph, desktop/mobile screenshots and no uncaught browser errors. Unauthorized decisions and the disabled demo seed route are rejected. Exact observed values are in reports/live-local-stack.json; no model-effectiveness or latency claim is made from this smoke.
Windows Invoke-WebRequest http://localhost:3000/api/health (outside restricted tool network)
PASS: the user-facing Windows URL reaches the frontend proxy and actual backend health endpoint.
/root/mulenet-verification-runtime/bin/python .tools/record-live-runtime.py --keep-alive-windows-pid <verified owned PID>
PASS: actual service states and private-only bindings recorded without container environment values or credentials.
```

Live local URL: http://localhost:3000. This is not a public internet deployment,
does not operate real bank accounts and remains clearly marked research/synthetic.
Read the generated [browser/data-flow receipt](../reports/live-local-stack.json),
[service-state receipt](../reports/live-local-services.json) and
[non-secret identity receipt](../reports/live-local-users.json).

## Phase 5 Continuation: Current Minimal Runtime Acceptance (2026-12-11)

Files changed: the ML Dockerfile and generated OS inventory lock; hardened
Testcontainers ML configuration; image verifier and negative gate tests; CI's
actual-image smoke; generated image/SBOM/scan, Python and stack/browser receipts;
README, security ledger, runbook, decisions and checklist. The public preview
and protected local stack were preserved. No credentials or auth controls were
weakened, and no vulnerability exception was added.

The former Debian image finding is closed for the measured project-built Wolfi
image, not for every possible future image. The retained candidate/inventory
collection reports are explicitly not substituted for current-source acceptance.
Existing generated real-stack/browser receipts match the current source; their
execution dates and synthetic scope remain visible. The local aggregate is not
a hosted CI result or production approval.

Commands and observed output summaries (Windows uses the existing locked
`.tools/runtime/Scripts/python.exe`; the full suite uses the existing frozen
Linux runtime with process-local trust for this exact checkout):

```text
python scripts/verify_ml_image.py --wsl
PASS: actual network-isolated, non-root, read-only image; dropped capabilities, no-new-privileges, imports, copied-source hashes and reviewed OS lock verified in reports/ml-image.json.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/reports:/reports -v mulenet-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --timeout 30m --scanners vuln --format json --output /reports/trivy-ml.json --exit-code 1 mulenet/ml:local
PASS: advisory database downloaded successfully; actual image scanned without severity exclusions or an ignore file. Raw result is reports/trivy-ml.json.
python -m pytest ml_service/tests/test_ml_image.py ml_service/tests/test_security_tools.py -q
PASS: targeted inventory, runtime identity, copied-source and fail-closed gate regression checks.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet /root/mulenet-verification-runtime/bin/python scripts/record_tests.py --phase security-python --coverage
PASS: complete suite, no failures/skips; unchanged-source and per-module coverage gates pass. Measured outcomes and warnings are retained in reports/security-python-tests.json. Deprecated dependency APIs remain warnings, not hidden skips.
python -m ruff check ml_service scripts
python -m ruff format --check ml_service scripts
python -m mypy
PASS: lint, formatting and strict core typing.
python scripts/render_readme_metrics.py --check
python scripts/check_repo_hygiene.py
PASS: measured tables unchanged and README/link/retired-path checks pass.
python scripts/security_gate.py
PASS: local receipt aggregate; source freshness, same-image identity and unresolved-finding checks remain enforced. No production approval.
git diff --check
PASS: no whitespace errors; existing checkout line-ending warnings remain visible.
```

Claims corrected: README no longer calls the accepted current ML image an
unresolved Debian finding. Clean-machine reproduction is explicitly still open:
the earlier clean-clone receipt reused a local image and selected its test model.
The historical successful Make receipt is preserved without inflating its scope.
Local Compose startup is documented only for its same-timestamp synthetic smoke;
the cross-partition ordering observation remains open. Full-network AMLworld,
fresh clean-machine provisioning, hosted CI and production deployment are not
completed by this checkpoint.

Publication evidence: implementation commit
`2fdd1fe62a2e9105ff5336de94f600941f49bb16` was scanned before publication.
The following evidence-only checkpoint preserves the generated scan and its
triage; it does not rewrite or amend the scanned implementation commit.

```text
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker run --rm -v /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet:/repo:ro -v /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/reports:/reports zricethezav/gitleaks:v8.30.1 git /repo --config /repo/.gitleaks.toml --log-opts=--all --redact --report-format json --report-path /reports/gitleaks-history.json
FINDINGS RETAINED: scanner completed with its findings status, not a clean raw scan; redacted historical fingerprints and generated-checksum findings remain in reports/gitleaks-history.json.
python scripts/triage_secrets.py
PASS: no untriaged findings; historical rotation is operator-attested and source checksums are verified against actual Git blobs. No new exemption added.
python scripts/security_gate.py
PASS: refreshed history and triage hashes bound into the local aggregate. Hosted security/verification still require their own successful executions.
```

## Phase 5 Follow-up: Fresh Nginx Advisory Remediation (2026-12-11)

The published runtime checkpoint triggered real hosted checks. The ML image,
backend image, source/dependencies, both platform-bound Python retraining jobs,
public-site acceptance and real-stack/browser/latency job passed. The
[investigator job](https://github.com/anmoliot/MuleNet/actions/runs/48774784887/job/149947751816)
failed its image scan after a fresh build. The Java advisory job is separate;
an in-progress check is not called passed.

The local repeat identified vulnerable Nginx despite the distribution-package
refresh. The [maintainer advisories](https://nginx.org/en/security_advisories.html)
and official registry identify the patched stable image. Changed only the
frontend base pin/patch epoch, its generated smoke/scan/SBOM and browser/stack
receipts, local running-service receipt, and security/decision/audit documentation.
Unfinished clean-provisioning changes are preserved separately and are not
included in this security checkpoint. No advisory suppression was introduced.

```text
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD/reports:/reports" -v mulenet-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --quiet --timeout 30m --scanners vuln --format json --output /reports/runs/trivy-frontend-refresh-20261211.json --exit-code 1 mulenet/frontend:local
FAILED AS EXPECTED: raw findings on the prior image retained; not overwritten or treated as scanner noise.
docker buildx imagetools inspect nginx:1.30.9-alpine
PASS: official multi-platform image and immutable digest verified before changing the pin.
docker build -t mulenet/frontend:local frontend
PASS: patched stable server, signed vendor package refresh and current application build.
python scripts/verify_frontend_image.py --wsl
PASS: actual non-root/read-only container, dropped capabilities, no network, headers, log scrubbing and malformed-origin rejection.
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD/reports:/reports" -v mulenet-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --quiet --timeout 30m --scanners vuln --format json --output /reports/trivy-frontend.json --exit-code 1 mulenet/frontend:local
PASS: actual replacement image; no severity exclusions or ignore file.
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD/reports:/reports" -v mulenet-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --quiet --timeout 30m --format cyclonedx --output /reports/sbom-frontend-image.json mulenet/frontend:local
PASS: replacement-image SBOM generated.
bash scripts/prepare_linux_browser.sh --refresh-source
PASS: existing locked isolated dependencies retained; fixture source refreshed and verified against checkout.
```

Docker/Bash commands above run in WSL with this repository as the working
directory and its reports directory mounted into the scanner. Browser results
come from the actual Java-launched stack, not the manually running website:
current real-Keycloak and demo desktop/mobile receipts pass with unchanged
source, no retries/skips and no API mocks. The complete parent Java execution
subsequently passed with unchanged source and the policy coverage gate satisfied.

```text
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 MULENET_TEST_MODEL_DIR=../artifacts/repro-phase6-drift-sim-temporal MULENET_ML_TEST_IMAGE=mulenet/ml:local MULENET_BROWSER_NODE=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-browser/node-v22.20.0-linux-x64/bin/node MULENET_BROWSER_FRONTEND_DIR=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-browser/frontend /root/mulenet-verification-runtime/bin/python scripts/record_maven_tests.py --tests ClientContractTest,PrivacyCodecTest,ReviewPolicyTest,SecurityBoundaryTest,StageTelemetryTest,OidcBrowserTest,PlatformBrowserTest,PlatformIntegrationTest
PASS: BUILD SUCCESS; no failed/skipped cases, policy line/branch coverage accepted, source unchanged. Parent and derived browser/Java receipts were generated from this execution, not assembled from unrelated runs.
python scripts/security_gate.py
PASS: refreshed local aggregate with the patched frontend scan/smoke and complete current parent Java receipt; hosted acceptance remains separate.
python scripts/render_readme_metrics.py --check
python scripts/check_repo_hygiene.py
git diff --check
PASS: generated metric tables unchanged, hygiene checks pass, no whitespace errors.
```

The patched image was also installed into only the local investigator frontend
using `docker compose -f docker-compose.yml -f docker-compose.oidc.yml -f .tools/live-compose.yml up --detach --no-deps --no-build frontend`.
Its running image identity matches the smoke/scan; a Windows
`Invoke-WebRequest http://localhost:3000/api/health` reaches the actual backend.
The non-secret local service-state recorder confirms loopback-only bindings and
an internal ML service. Existing data, credentials, backend and the public local
preview were not replaced. This is local research deployment, not production
approval or public internet hosting. New hosted checks must cover the patch.

## Phase 6 Continuation: Self-Provisioning Clean Checkout

Changed Makefile, `scripts/accept_clean_checkout.py` and focused reproducibility
tests, plus the runbook and ADR-039. Benchmark/Java targets now build a dedicated
current-source ML image and select the same run's synthetic account candidate.
The recorder rejects inherited provisioning overrides and pre-existing run
inputs, then binds actual image identity, verified image receipt and generated
model-manifest hashes. No primary dataset is replaced by a simulator.

```text
python -m pytest ml_service/tests/test_reproducibility.py -q
PASS: existing reproducibility checks plus fresh-image/model/override and smoke-identity rejection tests. This is targeted evidence, not full Make acceptance.
python -m ruff check scripts/accept_clean_checkout.py ml_service/tests/test_reproducibility.py
python -m ruff format scripts/accept_clean_checkout.py ml_service/tests/test_reproducibility.py
PASS after formatting the new test block; no metric/reference changed.
make -n DATASET=sim ALLOW_SYNTHETIC=1 RUN_ID=provisioning-check EPOCHS=2 bench test
PASS: GNU Make expands a dedicated image build and source verifier before actual benchmark and Java commands. Dry-run output is not runtime acceptance.
python scripts/record_tests.py --phase reproducibility ml_service/tests/test_reproducibility.py
PASS: focused checks repeated with unchanged source, no failures/skips; generated receipt retained in reports/reproducibility-tests.json.
```

Implementation checkpoint `60fd3a8928514593c75c05f6deb5b8501663fc50`
was then cloned into a separate native-Linux directory, without ignored models,
raw/generated data, Python environments, browser dependencies or installation
secrets. The actual literal Make chain completed successfully with unchanged
source. Review on 2026-12-12 retained its generated receipts without editing any
measurement.

```text
git -c safe.directory=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet -c safe.directory=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.git clone --no-local --branch phase-6-clean-provisioning /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet /root/mulenet-clean-60fd3a8
PASS: fresh clone of the immutable source checkpoint; exact process-local ownership trust only.
env JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 PATH=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-tools:/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-browser/node-v22.20.0-linux-x64/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin /root/mulenet-verification-runtime/bin/python scripts/accept_clean_checkout.py --dataset sim --allow-synthetic --run-id clean-60fd3a8 --epochs 2
PASS: the stdlib-only recorder ran make setup data train eval bench test lint from the clean clone. Make created a fresh locked environment, trained fresh candidates, selected its own model and built/source-verified its dedicated ML image. No inherited test-model/image override or pre-existing run candidate/image was accepted. The generated clean-checkout receipt records successful exit, initial cleanliness, unchanged source and verified provisioning.
Byte-preserving copies of reports/clean-checkout.json, reports/runs/clean-60fd3a8/, matching Java/Python receipts and individual raw network timings
PASS: retained under reports; the full log remains local in .tools/clean-checkout-60fd3a8.log. Root latency inputs were promoted from these exact generated bytes, not manually edited.
Get-FileHash comparison of raw timings, matching benchmark test receipt and promoted root inputs
PASS: raw/test digests match their recorded bindings; both root inputs match retained run-specific files byte-for-byte.
python scripts/render_readme_metrics.py
python scripts/render_readme_metrics.py --check
PASS: README and architecture latency tables plus their metric manifest regenerated from measured JSON; model-only/component values were not invented.
```

This is short explicit-simulator acceptance using installed host tools and vendor
caches, not a pristine OS, primary AMLworld result or production certification.
The run-specific prediction files are generated simulator evaluation outputs;
no supplier CSV, model weights or installation secret was copied into Git.

The published security checkpoint also completed both hosted workflows:
[Verification](https://github.com/anmoliot/MuleNet/actions/runs/48777553835)
and [Security](https://github.com/anmoliot/MuleNet/actions/runs/48777553704).
This includes the previously pending Java advisory job. Those successes do not
pre-approve subsequent clean-provisioning/triage changes.

### Run-Receipt Checksum Review

The pre-publication directory scan of the new receipts completed with findings,
retained in `reports/runs/clean-evidence-secrets-20261212.json`; it was not called
a clean scan. It identified source-checksum entries in run-isolated image and
test receipts. The existing verifier accepted top-level report paths only.
Updated `scripts/triage_secrets.py` to allow the canonical bounded run directory
syntax, while retaining actual same-path Git-blob/ancestry proof and all existing
credential gates. Expanded the existing regression test to cover nested browser
and backend receipts, invalid/deeper/traversal paths, alternate finding rules and
missing source proof. No scanner directory is ignored and no new fingerprint
exception was added.

```text
gitleaks dir /repo/reports/runs/clean-60fd3a8 --config /repo/.gitleaks.toml --redact --report-format json --report-path /reports/runs/clean-evidence-secrets-20261212.json
FINDINGS RETAINED: directory collection is not historical Git proof or passed release acceptance. The subsequent full-history scan must independently verify committed objects.
python -m pytest ml_service/tests/test_security_tools.py -q
PASS: current checksum, inventory/image, credential-rotation and fail-closed security-tool regression checks.
python -m ruff check ml_service scripts
python -m ruff format --check ml_service scripts
PASS: lint and formatting.
docker build -f ml_service/Dockerfile -t mulenet/ml:local .
PASS: current image rebuilt after the copied regression-test source changed; existing running services were not silently replaced.
```

### GitHub Publication Preflight (2026-12-12)

The operator requested publication of the current project changes on
`phase-6-clean-provisioning`. No merge to `main` or live-service replacement is
part of this publication. Existing generated receipts retain their original
scope; a push is not acceptance of the unfinished full-network benchmark or
later hosted security jobs.

```text
PYTHONDONTWRITEBYTECODE=1 /root/mulenet-verification-runtime/bin/python -m pytest ml_service/tests/test_security_tools.py -q -p no:cacheprovider
PASS: 15 tests passed in WSL; no skips or failures.
PYTHONDONTWRITEBYTECODE=1 /root/mulenet-verification-runtime/bin/python scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports.
git diff --check
PASS: no whitespace errors; Git noted LF normalization for the generated ML-image receipt.
```

## Phase 5 Follow-up: Archive-Only Scanner Boundary (2026-12-13)

Changed `scripts/scan_image_archive.py`, `scripts/security_gate.py`, focused
archive regression tests, both hosted workflows, ADR-041, runbook/security notes
and generated receipts. The trusted Docker CLI exports the image. The pinned
scanner receives no daemon socket or repository mount: only the verified archive
read-only plus private native-Linux cache/output. The verifier checks config,
index/manifest and layer digests without extracting untrusted paths, then binds
the raw scan/SBOM to the actual image and scanner source. Failed archive attempts
cannot be superseded by an older tag-based scan. CI discards inherited image
receipts before rebuilding. No severity exclusion or vulnerability waiver added.

Observed hosted source checkpoint `d9dc204` is not green:
[Verification](https://github.com/anmoliot/MuleNet/actions/runs/48934748747) and
[Security](https://github.com/anmoliot/MuleNet/actions/runs/48934748731) failed
because Maven Central returned HTTP 429 resolving the parent POM. The Java test
phase never ran in the failing job; the backend runtime build also failed before
its scan. Other jobs passed, including Java advisories and full-history secret
triage. These logs do not establish a passing publication or a code regression.

Commands below use the existing frozen Linux interpreter in WSL from the repo
root, except the explicitly shown Windows interpreter checks. They do not rotate
credentials, replace live services or change model decisions.

```text
.tools/runtime/Scripts/python.exe -m pytest ml_service/tests/test_image_archive.py ml_service/tests/test_security_tools.py -q
PASS: archive identity/layer tampering, links/duplicates, no-socket command construction, scan mismatch, source/SBOM binding and stale failed-receipt rejection checks.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet /root/mulenet-verification-runtime/bin/python scripts/record_tests.py --phase security-python --coverage
PASS: reports/security-python-tests.json records the complete current-source suite, no failures/skips, unchanged source and coverage above the configured per-module/overall gates. Existing dependency warnings remain visible.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker build -f ml_service/Dockerfile -t mulenet/ml:local .
PASS: final source image rebuilt after the last regression-test edit.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec /root/mulenet-verification-runtime/bin/python scripts/verify_ml_image.py
PASS: exact copied source, OS inventory, isolated non-root/read-only container and required imports verified; generated image ID retained in reports/ml-image.json.
.tools/runtime/Scripts/python.exe -m ruff check ml_service scripts
.tools/runtime/Scripts/python.exe -m ruff format --check ml_service scripts
.tools/runtime/Scripts/python.exe -m mypy
PASS: lint, formatting and strict core typing.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
git diff --check
PASS: repository/link checks, unchanged generated metric tables and no whitespace errors. Existing checkout EOL warnings are not suppressed.
```

### Current-Source Local Security Gate (2026-12-14)

Refreshed stale ML image and platform-test evidence after the latest scanner,
Compose patch-epoch and test changes. No severity exclusions, manual metric edits,
Docker-socket scanner mounts or stale receipt substitutions were used.

```text
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker build -f ml_service/Dockerfile -t mulenet/ml:local .
PASS: BuildKit produced mulenet/ml:local with image ID sha256:c7bae8cd53b8dd1835b60e4eae1b55ac0355f803c266638a2a1521f34efe5cc0.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec /root/mulenet-verification-runtime/bin/python scripts/verify_ml_image.py
PASS: {"pass":true,"image_id":"sha256:c7bae8cd53b8dd1835b60e4eae1b55ac0355f803c266638a2a1521f34efe5cc0","network":"none"}.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec /root/mulenet-verification-runtime/bin/python scripts/scan_image_archive.py --service ml --cache-dir /root/mulenet-archive-scan-80cb606a/cache
PASS: no-socket, read-only archive scan; exit codes [0,0], zero findings; receipt binds the exact image/config/archive, SBOM, Trivy digest and scanner source. SHA-256 report 93951d0de533a39cf63f7e86b019e85a4ddb921290cb4508fdaecea6d8417813.
$env:MULENET_TEST_MODEL_DIR='../artifacts/repro-phase6-drift-sim-temporal'
$env:MULENET_ML_TEST_IMAGE='mulenet/ml:local'
$env:MAVEN_OPTS='-Daether.transport.http.retryHandler.count=8 -Daether.transport.http.retryHandler.interval=10000 -Daether.transport.http.retryHandler.intervalMax=120000'
$env:WSLENV='MULENET_TEST_MODEL_DIR/u:MULENET_ML_TEST_IMAGE/u:MAVEN_OPTS/u'
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl
PASS: BUILD SUCCESS; 13 passed, 0 failed, 0 skipped across PlatformIntegrationTest, ClientContractTest, PrivacyCodecTest, ReviewPolicyTest, SecurityBoundaryTest and StageTelemetryTest; source unchanged; ReviewPolicy line/branch coverage 100% (4/4, 2/2).
.tools/runtime/Scripts/python.exe scripts/security_gate.py
PASS: all 10 local receipt checks passed: dependency-check, Gitleaks triage, npm audit, platform tests, Python security, Python security tests, backend/frontend/ML Trivy scans and unsafe-call paths. production_approved=false; scope is local receipt aggregation, not hosted CI or deployment approval.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: no retired-path, README-link or claim hygiene findings.
.tools/runtime/Scripts/python.exe -m ruff check ml_service scripts
PASS: all checks passed.
.tools/runtime/Scripts/python.exe -m ruff format --check ml_service scripts
PASS: 88 files already formatted.
.tools/runtime/Scripts/python.exe -m mypy
PASS: no issues in 13 source files.
```

The current generated evidence is in [security-gate.json](../reports/security-gate.json),
[platform-tests.json](../reports/platform-tests.json), [image-scan-ml.json](../reports/image-scan-ml.json)
and the corresponding raw Trivy/SBOM reports. Backend and frontend archive receipts
also pass. The backend image's first rebuild compiled and upgraded sqlite to its
vendor-fixed package, but BuildKit returned a nonzero final snapshot-export error;
its resulting image passed the isolated Java runtime smoke and current archive scan.
That Docker build command is not counted as a clean build pass.

This checkpoint is pushed as ea158e5. Hosted Verification passed
(https://github.com/anmoliot/MuleNet/actions/runs/49215267662); Security run
49215267894 is still in progress, with source/dependency and both runtime-image
jobs already passing and Java advisories pending at this log update. The
full-network AMLworld model evaluation remains unimplemented; the existing
full-file reports are topology/split feasibility audits only, not model metrics.

A preliminary manual archive scan failed because a Windows-mounted cache could
not apply required permissions; that failure was not called clean. The successful
native-Linux archive scans and current-image receipts are recorded above and in
reports/. The temporary approval-review usage limit and a later transport
interruption were resolved by checking process state and rerunning the missing
checks; neither was counted as acceptance evidence.

### Current-Commit Clean-Checkout Acceptance (2026-12-14)

The literal Make acceptance ran in a newly cloned Linux checkout of the pushed
commit, with simulator use explicitly opted in. The recorder required an initially
clean Git tree, no inherited model/image overrides, unchanged source, and a newly
trained candidate plus a run-specific ML image verified against copied source and
the OS package lock.

```text
wsl --user root --cd /root/mulenet-clean-ea158e5 --exec env -u MULENET_TEST_MODEL_DIR -u MULENET_ML_TEST_IMAGE GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/root/mulenet-clean-ea158e5 JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 MAVEN_OPTS=-Daether.transport.http.retryHandler.count=8 PATH=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-tools:/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-browser/node-v22.20.0-linux-x64/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin /root/mulenet-verification-runtime/bin/python scripts/accept_clean_checkout.py --dataset sim --allow-synthetic --run-id clean-ea158e5 --epochs 2
PASS: reports/clean-checkout.json records passed=true, exit_code=0, initial_git_clean=true, source_unchanged=true and git_sha ea158e591d48469d1dad7379455585d50e535805.
make DATASET=sim RUN_ID=clean-ea158e5 EPOCHS=2 ALLOW_SYNTHETIC=1 setup data train eval bench test lint
PASS: Make exited 0; 99 Python tests passed, 13 Java platform tests passed, no skips/failures; policy line/branch coverage 100%; Python coverage 91.98%, all core files above 80%; Ruff, formatting, mypy, unsafe-path, hygiene, README and frontend lint passed.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py
PASS: rendered README/architecture tables from reports/latency-pipeline.json generated by the clean run; raw timing SHA-256 and benchmark test receipt SHA-256 both match the report.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports.
```

The generated synthetic/local report measures HTTP steady p50 24.185551 ms and
burst p95 1731.5160596 ms; Kafka-to-SSE steady p50 317.140338 ms and burst p95
3122.4875963 ms. The report contains the full p50/p95/p99 intervals and
limitations; these local simulator-workload measurements are not deployment
capacity or AMLworld effectiveness results. Evidence is retained in
[clean-checkout.json](../reports/clean-checkout.json),
[latency-pipeline.json](../reports/latency-pipeline.json) and
[run-isolated artifacts](../reports/runs/clean-ea158e5/).

### Full-Network AMLworld Temporal Baseline (2026-12-14)

Added an all-edge/all-account USD temporal XGBoost flow baseline for HI-Small
and LI-Small. Training materializes only train/validation snapshots and never
calls the future-label function for test snapshots. Evaluation is a separate
command. The fixed entity split remains `not_estimable`; these reports are not
GNN, typology, cash-out lead-time, or production-effectiveness evidence. The
legacy small-component diagnostic files are preserved under their original
unsuffixed names.

```text
.venv\Scripts\python.exe scripts/reproduce.py train --dataset amlworld --run-id amlworld-full-v3
PASS: exit 0; immutable HI-Small and LI-Small USD flow bundles trained; VAL-only early stopping, calibration and threshold selection recorded.
.tools\runtime\Scripts\python.exe scripts/reproduce.py eval --dataset amlworld --run-id amlworld-full-v3
PASS: exit 0; full fixed temporal test partitions evaluated and reports written to reports/metrics-amlworld-HI-Small-temporal.json and reports/metrics-amlworld-LI-Small-temporal.json. Both reports include 1,000-resample 95% intervals, test class balance, the non-estimable entity split and explicit limitations. Repeated runs produced identical metric values.
.tools\runtime\Scripts\python.exe -m pytest -q ml_service/tests/test_reproduction_commands.py ml_service/tests/test_amlworld_full_eval.py
PASS: 9 passed, 0 failed; feature parity, future-label isolation, train/test partition separation, immutable bundle/metrics hashes, both-variant routing and run-scoped manifest retention.
.tools\runtime\Scripts\python.exe scripts/record_tests.py --phase security-python --coverage
PASS: reports/security-python-tests.json records 105 passed, 0 failed, 0 skipped; coverage 91.98%, no core module below 80%, source unchanged.
.tools\runtime\Scripts\python.exe -m mypy
PASS: no issues in 13 strict core source files.
.venv\Scripts\python.exe scripts/render_readme_metrics.py
PASS: regenerated README and architecture metrics from reports; no values hand-edited.
.tools\runtime\Scripts\python.exe scripts/aggregate_reports.py
PASS: aggregated simulated and full-network reports while preserving entity-split non-estimability.
.tools\runtime\Scripts\python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports.
.tools\runtime\Scripts\python.exe scripts/check_unsafe_paths.py
PASS: no unsafe Python deserialization findings.
.tools\runtime\Scripts\python.exe scripts/check_repo_hygiene.py
PASS: no retired-path, README-link or claim hygiene findings.
.venv\Scripts\python.exe scripts/security_gate.py
FAIL: 9 of 10 local receipt checks pass; trivy-ml is stale against the new ML source tree and requires a rebuilt image. This Windows environment has no Docker CLI and WSL launch is denied; no old receipt was relabeled as current.
.tools\runtime\Scripts\ruff.exe check ml_service scripts
PASS: all Python source checks passed.
.tools\runtime\Scripts\ruff.exe format --check ml_service scripts
PASS: 90 files already formatted.
Get-FileHash artifacts/amlworld-full-v3-amlworld-HI-Small-temporal/manifest.json,reports/runs/amlworld-full-v3/manifest-amlworld-HI-Small.json,artifacts/amlworld-full-v3-amlworld-LI-Small-temporal/manifest.json,reports/runs/amlworld-full-v3/manifest-amlworld-LI-Small.json
PASS: each artifact manifest SHA-256 matches its run-scoped copy.
git diff --cached --check
PASS: no whitespace errors; command produced no findings.
```

The [generated AMLworld reports](../reports/metrics.json) retain the weak and
variant-dependent measured performance, sparse-label uncertainty, and cost
assumptions marked as hypothetical. Each evaluation-only bundle includes XGBoost
UBJ, skops calibration, policy binding, Git SHA/dirty marker, timestamp, data and
feature-schema hashes, plus the evaluation report hash in its manifest. The
current local [security gate](../reports/security-gate.json) remains red only
for the stale ML image receipt; hosted runs for the earlier `ea158e5` checkpoint
passed, but the current source still needs a fresh hosted workflow result.

### Smoke Reference Regeneration Gate (2026-12-14)

Added a manually gated CI path that records two independent synthetic smoke
runs per pinned hosted platform, requires exact agreement, and retains both
raw reports. The hosted Linux and Windows candidate jobs both passed. Each new
measurement exactly matched its previous platform reference (zero differences);
the recipe hash changed only because the new AMLworld evaluator is included in
the hashed source set. The existing recorder generated the replacement
references from the retained reports. The normal smoke comparison is still the
acceptance gate and has now passed against both refreshed references. Local evaluation was not used
because this checkout has Python 3.13.7 instead of the locked 3.13.18 runtime,
and DNS prevents downloading the pinned runtime.

```text
.venv\Scripts\python.exe -m pytest ml_service/tests/test_reproducibility.py -q
PASS: 12 passed, 0 failed in 32.25s.
.tools\runtime\Scripts\ruff.exe check scripts\generate_smoke_candidates.py
PASS: all checks passed.
.tools\runtime\Scripts\ruff.exe format --check scripts\generate_smoke_candidates.py
PASS: 1 file already formatted.
.venv\Scripts\python.exe -m py_compile scripts\generate_smoke_candidates.py
PASS: exit 0; no syntax errors.
.venv\Scripts\python.exe -c "import yaml; yaml.safe_load(open('.github/workflows/verification.yml', encoding='utf-8')); print('workflow YAML parses')"
PASS: workflow YAML parses.
git diff --check
PASS: exit 0; no whitespace errors.
$env:UV_CACHE_DIR=(Join-Path $env:TEMP 'mulenet-uv-cache'); $env:UV_PYTHON_INSTALL_DIR=(Join-Path $env:TEMP 'mulenet-uv-python'); .\.venv\Scripts\uv.exe run --frozen --all-groups python --version
BLOCKED: Python 3.13.18 download failed after retries because DNS could not resolve the upstream host; local metrics were not recorded.
uv run --frozen --all-groups python scripts/generate_smoke_candidates.py (ubuntu-24.04 and windows-2025 matrix)
PASS: both hosted jobs recorded two independent runs, exact candidate agreement, and uploaded the raw reports; acceptance_credit=false.
@'
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, 'scripts')
from eval_smoke import differences, recipe_sources, validate_golden
for platform in ('linux', 'windows'):
    old_raw = subprocess.check_output(['git', 'show', f'848ab5f^:reports/golden/eval-smoke-{platform}-x86_64.json'])
    golden = json.loads(Path(f'reports/golden/eval-smoke-{platform}-x86_64.json').read_bytes())
    old = json.loads(old_raw)
    metric_differences = len(differences(old['measurement'], golden['measurement']))
    validate_golden(golden, golden['environment'], recipe_sources())
    print(platform, {'old_metric_differences': metric_differences, 'recipe_matches_current_source': True, 'evidence_hashes_valid': True})
'@ | .\.venv\Scripts\python.exe -
PASS: Linux and Windows each have 0 metric differences from their prior golden; current recipe and all four evidence digests validate.
.venv\Scripts\python.exe scripts\record_smoke_golden.py reports\runs\eval-smoke-linux-9676b77a8d3c419eb68ff2e24e96afd0-1.json reports\runs\eval-smoke-linux-9676b77a8d3c419eb68ff2e24e96afd0-2.json --replace-reviewed-reference
PASS: recorded reports/golden/eval-smoke-linux-x86_64.json; 2 report hashes verified; candidate generator correctly reports acceptance_passed=false.
.venv\Scripts\python.exe scripts\record_smoke_golden.py reports\runs\eval-smoke-windows-59cade7ec3834e47befdfd3df5d520d2-1.json reports\runs\eval-smoke-windows-59cade7ec3834e47befdfd3df5d520d2-2.json --replace-reviewed-reference
PASS: recorded reports/golden/eval-smoke-windows-x86_64.json; 2 report hashes verified; candidate generator correctly reports acceptance_passed=false.
@'
import json, sys
from pathlib import Path
sys.path.insert(0, 'scripts')
from eval_smoke import recipe_sources, validate_golden
for platform in ('linux', 'windows'):
    path = Path(f'reports/golden/eval-smoke-{platform}-x86_64.json')
    golden = json.loads(path.read_bytes())
    validate_golden(golden, golden['environment'], recipe_sources())
    print(platform, {'evidence_reports': len(golden['evidence']), 'evidence_hashes_valid': True, 'recipe_matches_current_source': True})
'@ | .\.venv\Scripts\python.exe -
PASS: both current-source recipe hashes match; all four evidence report digests verify.
```

No benchmark metric was edited to mask the recipe mismatch.

### Hosted Acceptance and NVD Credential Wiring (2026-12-14)

The [Verification workflow](https://github.com/anmoliot/MuleNet/actions/runs/49231095598)
completed successfully after the refreshed Linux and Windows references were
committed. Both Python platform jobs passed lint, formatting, strict typing,
the unit/coverage suite and the generated smoke comparison with no differences.
The actual-stack Java job passed platform policy, investigator browser,
Keycloak/PKCE and latency test phases; both frontend/site jobs passed. The
latency output remains a CI artifact and is not promoted into the README or
reports without its raw timing ledger.

The OWASP Java advisory check is a separate security workflow. Its source,
history and current-image jobs passed, but Dependency-Check failed closed: the
runner reported no NVD API key, then the NVD update returned a gateway timeout
with no data. Added fail-fast enforcement for `NVD_API_KEY` and configured
Dependency-Check to read the masked secret by environment-variable name, not a
command-line argument. This follows the [official Maven plugin guidance](https://dependency-check.github.io/DependencyCheck/dependency-check-maven/configuration.html).
A fresh security run is required after the repository secret is configured;
the failed unauthenticated scan is not represented as green.

```text
uv run --frozen --all-groups python scripts/eval_smoke.py --allow-synthetic --out .tools/ci/eval-smoke.json (ubuntu-24.04 and windows-2025)
PASS: both reports say comparison_status=compared, passed=true, differences=[].
uv run --frozen --all-groups python scripts/record_tests.py --phase python --coverage --out .tools/ci/python-tests.json (ubuntu-24.04 and windows-2025)
PASS: both platform test/coverage receipts passed.
uv run --frozen --all-groups python scripts/record_maven_tests.py --out .tools/ci/platform-tests.json
uv run --frozen --all-groups python scripts/record_maven_tests.py --tests PlatformBrowserTest,ReviewPolicyTest --out reports/frontend-java-tests.json
uv run --frozen --all-groups python scripts/record_maven_tests.py --tests OidcBrowserTest,ReviewPolicyTest --out reports/oidc-java-tests.json
uv run --frozen --all-groups python scripts/bench_pipeline.py --allow-synthetic --out .tools/ci/latency-pipeline.json
PASS: all four actual-stack phases exited 0 with zero failed/skipped tests; latency report status=measured.
mvn -o -B -ntp -f backend\pom.xml validate
PASS: BUILD SUCCESS.
mvn -B -ntp dependency-check:check (security run before NVD secret wiring)
FAIL CLOSED: no NVD API key; NVD update returned a gateway timeout and no vulnerability documents; no stale report was accepted.
.venv\Scripts\python.exe -c "import yaml; yaml.safe_load(open('.github/workflows/security.yml', encoding='utf-8')); print('security workflow YAML parses')"
PASS: security workflow YAML parses.
git diff --check
PASS: exit 0; no whitespace errors.
```

### Hosted Clean-Checkout Acceptance and Resolver Retry Correction (2026-12-16)

The [complete Verification run](https://github.com/anmoliot/MuleNet/actions/runs/49236694616)
passed for `d105252`, including the newly added clean-checkout job, both Python
platforms, both frontend jobs and all real-stack Java/browser/latency phases.
The [original artifact](https://github.com/anmoliot/MuleNet/actions/runs/49236694616/artifacts/16727354233)
was downloaded and its ZIP SHA-256 matched the upload log. Its generated
clean-checkout receipt and run-isolated reports were copied byte-for-byte into
`reports/`; no metric was edited. The archive includes the full Make log but
omits the separate raw network timing ledger, so its latency numbers were not
promoted into the README. Future workflow uploads include the raw ledger and
associated test receipts.

The separate [Security run](https://github.com/anmoliot/MuleNet/actions/runs/49236694466)
passed source/dependency/history checks and current-source ML image scanning,
but remains failed: the NVD key was absent and the backend image build failed
on a Maven Central HTTP 429 before compilation. Inspection of the [pinned
Resolver 1.9 source](https://github.com/apache/maven-resolver/blob/maven-resolver-1.9.22/maven-resolver-api/src/main/java/org/eclipse/aether/ConfigurationProperties.java)
showed that ADR-042 used newer transport-prefixed properties that this build
does not read. Replaced them with shared connector-prefixed properties in
`backend/.mvn/maven.config`, copied into Docker and used by CI/local Maven.
Added a real Maven/local-repository fault-injection verifier; it shortens only
test delays, never overrides the configured retry count, and does not contact
an external artifact repository. Fresh hosted build/scan acceptance is required
for this correction. The NVD secret remains an external requirement.

```text
python3 scripts/accept_clean_checkout.py --dataset sim --run-id ci-clean-49236694616 --epochs 2 --allow-synthetic (hosted Ubuntu)
PASS: make DATASET=sim RUN_ID=ci-clean-49236694616 EPOCHS=2 ALLOW_SYNTHETIC=1 setup data train eval bench test lint; exit_code=0, passed=true, initial_git_clean=true, source_unchanged=true, provisioning.verified=true.
Get-FileHash .tools/clean-checkout-d105252.zip -Algorithm SHA256
PASS: f9f6bb83da041faf3cee525ddd426d9049e809dd7f3a83892404a28be535300a, equal to GitHub's uploaded artifact digest.
Get-FileHash reports/clean-checkout.json; Get-FileHash .tools/hosted-clean-d105252/reports/clean-checkout.json
PASS: both be7e300242871ae0999320335d7e05e094186f334d97a7b6712093b4a09bf9b7.
python scripts/verify_maven_retries.py
PASS: reports/maven-retries.json records all scenarios passing: transient 429 recovered, persistent 429 exhausted the finite bound, and 404/401 failed without retries. Real Maven; not model or advisory acceptance.
.venv/Scripts/python.exe scripts/record_tests.py --phase maven-retry-config --out reports/runs/phase6-hosted/maven-tools-tests.json ml_service/tests/test_platform_tools.py
PASS: 10 tests, no failures or skips; source_unchanged_during_run=true. Local targeted checks, not a frozen-runtime full-suite claim. Python's existing pyreadline3 emitted a teardown warning after pytest; recorder and process returned 0.
.tools/agent-lint/bin/ruff.exe check ml_service scripts
PASS: All checks passed.
.tools/agent-lint/bin/ruff.exe format --check ml_service scripts
PASS: 92 files already formatted. The repository-pinned formatter was installed only in ignored workspace tooling; the inherited venv lacked its executable.
python -c "import yaml; from pathlib import Path; [yaml.safe_load(p.read_text(encoding='utf-8')) for p in Path('.github/workflows').glob('*.yml')]; print('PASS: workflow YAML parses')"
PASS: workflow YAML parses.
.venv/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports.
git diff --check
PASS: no whitespace errors; Git notes normal Dockerfile CRLF-to-LF normalization.
```

Claim changes: the DOD no longer says current AMLworld changes lack hosted
Verification or that the hosted ML image scan is unverified. Security is still
explicitly failed, and synthetic clean-checkout success is not AMLworld efficacy
or production deployment approval.

### Cross-Runtime Retry Failure Retained (2026-12-16)

The backend image build and scan passed in the [fresh Security run](https://github.com/anmoliot/MuleNet/actions/runs/49738001826)
for `029af56`. However, the real-Maven injection verifier failed on the hosted
runtime: both 429 scenarios stopped at the default bound, unlike the local
Maven run. Its unchanged [failure receipt](../reports/runs/phase6-hosted/maven-retries-resolver-mismatch.json)
is retained from artifact `16970124680`; this failure is not relabeled as an
NVD-only problem. The NVD secret check was not reached in that job.

Configured both explicit Resolver 1.9 connector and Resolver 2.x transport
namespaces with equal bounds, and extended the verifier to record Maven's
actual runtime. The next hosted result must verify this correction; local
Maven cannot establish hosted behavior. The locally installed Java runtime
used for the parent-POM fixture is not Java backend compilation evidence.

```text
Copy-Item .tools/maven-retry-mismatch/maven-retries.json reports/runs/phase6-hosted/maven-retries-resolver-mismatch.json
Get-FileHash .tools/maven-retry-mismatch/maven-retries.json; Get-FileHash reports/runs/phase6-hosted/maven-retries-resolver-mismatch.json
PASS: both b7add8119212de70014a320c5be7ebf3112b9d14812a9139f1211e5b03187b41; failed hosted measurements are unchanged.
python scripts/verify_maven_retries.py
PASS locally: all injected 429/404/401 scenarios satisfy the exact bounds; actual Maven runtime is recorded in reports/maven-retries.json. Hosted acceptance remains pending.
.venv/Scripts/python.exe scripts/record_tests.py --phase maven-retry-config --out reports/runs/phase6-hosted/maven-tools-tests.json ml_service/tests/test_platform_tools.py
PASS: 10 tests, zero failed/skipped; unchanged source during run. Existing pyreadline3 teardown warning remains visible; exit code 0.
```

### Verified Hosted Checkpoint and Local Website Probe (2026-12-16)

The [complete Verification run](https://github.com/anmoliot/MuleNet/actions/runs/49738522991)
passed for `5f81c3b`: clean-checkout Make acceptance, Linux/Windows Python,
investigator console, public site and all real-stack Java/browser/latency steps.
The newer [clean artifact](https://github.com/anmoliot/MuleNet/actions/runs/49738522991/artifacts/16972115650)
includes the raw timing ledger and associated test receipts. Its ZIP checksum
was verified against GitHub metadata; generated files were retained unchanged
under `reports/runs/ci-clean-49738522991/`. The root clean receipt now points to
this checkpoint. Raw timing and test-receipt hashes match the generated latency
report. The README latency numbers were not hand-edited or opportunistically
replaced with a different host's result.

The hosted retry verifier now passes on Maven 3.10.2, while the local verifier
passes on Maven 3.9.11. The original failed hosted report remains retained. The
[current Security run](https://github.com/anmoliot/MuleNet/actions/runs/49738522987)
passes source/dependency/history and ML-image checks, but is not green: the NVD
secret is still absent and persistent HTTP 429 responses exhausted the backend
Docker build's configured retry bound. The preceding backend scan success is
not substituted for this failed current-source build. The prior hosted Java
integration failure on `029af56` was also dependency-resolution throttling with
no tests executed, not a passed integration run.

Authorized WSL status/Docker inspection succeeded after the sandbox-only check
returned access denied. The existing restart-configured local stack is running.
Windows port 8080 is owned by Burp Suite and returns its HTML, not the backend;
the investigator frontend correctly proxies its API internally on port 3000.
No unrelated process, credentials, identity account or service binding was
changed. Added and executed a credential-free probe with strict JSON/issuer,
readiness, migration, loopback and unauthenticated-alert checks. It records
image references as references, not immutable identity attestations. The in-app
browser could not initialize its kernel assets, so no new live-browser-render
or login-workflow acceptance is claimed from these HTTP checks. The existing
Vercel static deployment was independently observed READY through its provider
API; it does not deploy the fraud backend.

```text
python3 scripts/verify_maven_retries.py (hosted Maven 3.10.2)
PASS: transient 429 recovered; persistent 429 exhausted exactly the declared bound; 404 and 401 were not retried. The unchanged report is reports/runs/phase6-hosted/maven-retries-linux.json.
Get-FileHash .tools/maven-retries-linux.zip
PASS: d78d073acb7cf3e6a95ea6429a9a2ed8fc641c30ab7efbb2c11c11bda1fb7a86, equal to GitHub's artifact digest.
Get-FileHash .tools/maven-retries-linux/maven-retries.json; Get-FileHash reports/runs/phase6-hosted/maven-retries-linux.json
PASS: both 6bc26bdd52a36573322bb7ddf4b069b1f528992b1b36eb1421116e7276f4ff6c.
python3 scripts/accept_clean_checkout.py --dataset sim --run-id ci-clean-49738522991 --epochs 2 --allow-synthetic
PASS: literal setup/data/train/eval/bench/test/lint chain; initially clean checkout, unchanged source, fresh model and verified run-specific image. Full original Make log is in the hosted artifact.
Get-FileHash .tools/clean-checkout-5f81c3b.zip
PASS: ac25334f4ad0f2404fa94212c6d524d5b902181f6b1340f8065f3500c55bcdba, equal to GitHub's artifact digest.
Structured PowerShell clean-receipt invariant and raw timing/test-receipt SHA-256 assertions, then Copy-Item of generated artifact files
PASS: clean/provisioning invariants and both digests verify; generated run reports, raw timings, test receipts and root clean receipt retained without metric edits.
wsl --status (authorized host execution)
PASS: Ubuntu WSL2 available; the sandbox-only invocation returned Wsl/E_ACCESSDENIED and was not represented as runtime absence.
python scripts/record_live_services.py --wsl
PASS: reports/runs/phase6-hosted/live-local-services.json records the actual console and JSON API, expected OIDC discovery, loopback-only published services, successful migration and HTTP 401 for an unauthenticated alert read. No credentials read/changed. Existing images are not current-source attestations.
python scripts/record_live_services.py --wsl --base-url http://localhost:8080 --out reports/runs/phase6-hosted/live-port-conflict.json
EXPECTED FAILURE: exit 1, Expected the actual investigator console. Retained the negative result; no unrelated response body or credential was recorded.
.venv/Scripts/python.exe scripts/record_tests.py --phase maven-retry-config --out reports/runs/phase6-hosted/maven-tools-tests.json ml_service/tests/test_platform_tools.py
PASS: 11 tests, zero failed/skipped, unchanged source; includes refusal of external/credential-bearing URLs and HTML API impostors. Existing pyreadline3 teardown warning remains visible; exit code 0.
.tools/agent-lint/bin/ruff.exe check ml_service scripts
PASS: All checks passed.
.tools/agent-lint/bin/ruff.exe format --check ml_service scripts
PASS: 93 files already formatted.
.venv/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports.
git diff --check
PASS: no whitespace errors; normal generated-JSON line-ending normalization warning only.
GitHub draft PR creation for phase-6-hosted-acceptance -> main
BLOCKED: connector returned HTTP 403 Resource not accessible by integration. Branch push succeeded; no PR was created and main was not merged.
```

Claim changes: the DOD cites the newer verified clean checkpoint with raw timing
evidence. Whole-project completion, current full security acceptance, model/image
freshness for the existing local installation and public deployment of the full
platform remain unclaimed. The local website URL is `http://localhost:3000/`.

### Phase 4 Follow-up: Observed Ledger Order (2026-12-17)

The branch `phase-4-event-ordering` starts from the published Phase 6 checkpoint
`c57a7fe`; its name identifies the backend subsystem being repaired, not a
rollback to an older project state. `phase-5-security` remains a separate older
branch. The default branch is still `main`. No merge to `main` is claimed.

Reproduced a tenant-wide timestamp rejection of legitimate older events from
different account-keyed Kafka partitions. The original failing test and its
unchanged receipt are preserved in commit `a0abd03`. Replaced the rejection with
a database-allocated transactional observation sequence and a non-regressing
event-time frontier. Feature snapshots require both event time and observed
ledger prefix. Earlier decisions and snapshots remain immutable; duplicates do
not advance the sequence. Every new decision records the knowledge basis,
sequence, frontier and out-of-order flag. Event-time lag is not network latency.
The additive migration preserves old rows as an explicitly unordered baseline
and removes runtime ledger update/delete privileges. It does not reconstruct
historical arrival order or retroactively repair old decisions.

Files changed: backend processing, additive Flyway migration, cross-partition
and database-upgrade tests, the default Java acceptance test list, generated
local receipts, architecture/contract/runbook/threat/audit/decision/DOD docs and
README status wording. README metric tables were not manually changed.

Commands below ran from the repository root. Java commands used the existing
locked Linux Python runtime and the explicitly selected current-schema synthetic
model at `artifacts/repro-phase6-drift-sim-temporal`; they are integration
fixtures, not AMLworld efficacy measurements. WSL required authorized host
execution; a sandbox denial was not treated as runtime absence.

```text
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 MULENET_TEST_MODEL_DIR=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/artifacts/repro-phase6-drift-sim-temporal MULENET_ML_TEST_IMAGE=mulenet/ml:test-phase4-ordering .tools/linux-runtime/bin/python scripts/record_maven_tests.py --tests EventOrderingIntegrationTest,ReviewPolicyTest --out reports/runs/phase4-ordering/red-ordering.json
EXPECTED FAILURE before the production fix: 1 failed, 2 passed, zero skipped; the older event never received decisions. Original failing source is preserved in a0abd03, not replaced by the green test's later assertions.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 MULENET_TEST_MODEL_DIR=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/artifacts/repro-phase6-drift-sim-temporal MULENET_ML_TEST_IMAGE=mulenet/ml:test-phase4-ordering .tools/linux-runtime/bin/python scripts/record_maven_tests.py --tests EventOrderingIntegrationTest,LedgerObservationMigrationTest,ReviewPolicyTest --out reports/runs/phase4-ordering/ordering-tests.json
PASS: 4 tests, zero failed/skipped, source unchanged, policy coverage gate passed. Actual PostgreSQL upgrade, failed insert rollback, explicit transaction rollback and tenant sequence isolation verified.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 MULENET_TEST_MODEL_DIR=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/artifacts/repro-phase6-drift-sim-temporal MULENET_ML_TEST_IMAGE=mulenet/ml:test-phase4-ordering .tools/linux-runtime/bin/python scripts/record_maven_tests.py --out reports/runs/phase4-ordering/platform-tests.json
PASS: 15 tests, zero failed/skipped, unchanged source; actual Kafka/PostgreSQL/Redis/ML, degradation, duplicates, DLQ, security boundaries, privacy, client contract, telemetry and ordering/upgrade checks. Generated bytes copied to reports/platform-tests.json.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 MULENET_TEST_MODEL_DIR=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/artifacts/repro-phase6-drift-sim-temporal MULENET_ML_TEST_IMAGE=mulenet/ml:test-phase4-ordering MULENET_BROWSER_NODE=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-browser/node-v22.20.0-linux-x64/bin/node MULENET_BROWSER_FRONTEND_DIR=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-browser/frontend .tools/linux-runtime/bin/python scripts/record_maven_tests.py --tests PlatformBrowserTest,OidcBrowserTest,ReviewPolicyTest --out reports/phase4-browser-java-tests.json
First attempts FAILED closed on a stale mirrored frontend Dockerfile, then an old Nginx image manifest. Unchanged failure receipts remain in reports/runs/phase4-ordering/browser-fixture-mismatch.json and browser-image-mismatch.json. Synchronized the exact source Dockerfile into the ignored runtime mirror and rebuilt the actual source image; no source or image checks disabled.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker build -t mulenet/frontend:local frontend
PASS: rebuilt the frontend image; retagging did not restart the existing live installation.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-runtime/bin/python scripts/verify_frontend_image.py
PASS: non-root/read-only/network-isolated image checks, security headers, query scrubbing and invalid-CSP refusal. Fresh image verification is not a vulnerability scan.
Repeat of the combined browser command above after prerequisite repair
PASS: 4 Java cases and policy coverage, no failures/skips, source unchanged. Actual Playwright receipts: 4 demo and 6 real Keycloak/Nginx OIDC cases expected, zero unexpected/skipped/flaky; desktop/mobile review/release/policy and read-only auditor checks, forged callback rejection and provider logout. Parent and derived receipts are retained unchanged.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 MULENET_TEST_MODEL_DIR=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/artifacts/repro-phase6-drift-sim-temporal MULENET_ML_TEST_IMAGE=mulenet/ml:test-phase4-ordering .tools/linux-runtime/bin/python scripts/bench_pipeline.py --allow-synthetic --out reports/runs/phase4-ordering/latency-pipeline.json
PASS: 3 Java cases, zero failed/skipped, unchanged source and policy coverage gate passed. Actual individual HTTP and Kafka-to-SSE requests under steady/burst load, no degraded decisions; generated percentiles and bootstrap intervals retained in the run-specific report, not promoted to README tables. Raw timing and test-receipt digests verified before retaining unchanged copies alongside the report.
.venv/Scripts/python.exe scripts/record_tests.py --phase ordering-tooling --out reports/runs/phase4-ordering/tooling-tests.json ml_service/tests/test_platform_tools.py
PASS: 11 focused Windows tooling tests, zero failed/skipped, source unchanged, exit zero. The existing pyreadline3 destructor warning remains visible; this is not clean frozen-runtime acceptance.
PowerShell source SHA-256 assertions over ordering-tests.json, platform-tests.json, phase4-browser-java-tests.json and the run-specific pipeline-bench-tests.json
PASS: all recorded source bytes match the checkout, zero failed/skipped cases and unchanged source during each execution.
git restore --source=HEAD --worktree -- reports/pipeline-bench-tests.json
PASS with authorized Git metadata access: restored only the historical generated root receipt overwritten by this benchmark. New generated receipt remains unchanged in the run folder; old README timing evidence retains its original root receipt. No user change was reverted.
.tools/agent-lint/bin/ruff.exe check ml_service scripts
PASS: All checks passed.
.tools/agent-lint/bin/ruff.exe format --check ml_service scripts
PASS: 93 files already formatted.
.venv/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports.
.venv/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: no retired-root-path or README link/claim findings; not a full credential audit.
git diff --check
PASS: no whitespace errors.
```

Successful local Java runs still emitted Surefire's forced-exit diagnostic after
its shutdown wait. Maven exited zero and the generated XML-derived receipts
passed; the diagnostic was not suppressed and is not a claim of clean shutdown.
Full local logs are retained in the ignored `.tools/platform-ordering-*.log`
files. Hosted checks and an existing-installation upgrade are separate from
these ephemeral-stack tests. No current-source security approval, full GNN
benchmark, public backend deployment or whole-project completion is claimed.

### Phase 6 Follow-up: Existing Installation Upgrade (2026-12-17)

The previous turn made concrete progress: the verified ordering implementation
and its regression evidence were committed and pushed as `0a8de7c`. The new
hosted [Verification](https://github.com/anmoliot/MuleNet/actions/runs/49993005215)
and [Security](https://github.com/anmoliot/MuleNet/actions/runs/49993005148) both
completed successfully. The NVD secret-presence step and actual Java advisory
scan passed; the previously missing key is not a current blocker at this
checkpoint. Historical failures are retained, not relabelled as successful.

Files changed in this follow-up: a credential-free existing-upgrade observer and
negative tests, a separately opt-in existing-identity Playwright probe and CLI
guard tests, normal frontend unit-test discovery, source-checksum triage with
narrow manifest-field proof/tests, generated upgrade/browser/image/advisory/test
evidence and status/runbook/model-card/audit/security/decision documentation.
No model recipe, dependency pin, policy threshold or README metric was changed.
The older model card's blanket unmeasured-AMLworld statement is corrected to
distinguish measured USD temporal flow baselines from unestablished full-network
GNN/topology and entity-generalization evidence.

All commands ran from the checkout root. Linux commands below used the explicit
WSL root execution boundary; this does not elevate the application containers.
No credential value was printed, no identity was provisioned/reset, and no
persistent service or volume was deleted. A hidden runtime keeper's initial
Windows launcher PID exited, but the actual Linux sleep process was independently
observed live over subsequent checks. No unattended uptime guarantee follows.

```text
git switch -c phase-6-local-upgrade
PASS: isolated follow-up from the published ordering/Phase 6 history; main unchanged.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker build --build-arg OS_PATCH_EPOCH=2026-12-17 -f backend/Dockerfile -t mulenet/backend:local .
PASS: current backend built with refreshed OS packages. Docker packaging skips tests by design; the separate hosted/local tests supply test evidence, not this build.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker build -f ml_service/Dockerfile -t mulenet/ml:local .
PASS: current-source ML image built from unchanged pins; import probe passed. Existing TorchScript deprecation warning remains visible.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-runtime/bin/python scripts/verify_ml_image.py --image mulenet/ml:local --out reports/runs/phase6-local-upgrade/ml-image.json
PASS: actual copied source/OS inventory, unprivileged identity, read-only filesystem, no-new-privileges, dropped capabilities and network-none import smoke. Bound to the image selected for this upgrade, not an arbitrary newer image.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-runtime/bin/python scripts/record_installation_upgrade.py --out reports/runs/phase6-local-upgrade/before.json
Initial attempts FAILED: a generic Docker observation error, then the explicit still-starting service check. Nullable container-health formatting was corrected; starting services were allowed to become healthy without restarting them. Original failed receipts remain before-initial-failure.json and before-starting-services.json. Final before observation PASS: complete local stack, loopback-only bindings, explicit research tenant and immutable database fingerprints recorded.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker exec mulenet-postgres-1 sh -c 'exec pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/mulenet-pre-v6-20261217.dump'
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker cp mulenet-postgres-1:/tmp/mulenet-pre-v6-20261217.dump .tools/mulenet-pre-v6-20261217.dump
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker exec mulenet-postgres-1 pg_restore --list /tmp/mulenet-pre-v6-20261217.dump
PASS: private custom-format backup created/copied outside Git and archive directory readable. Not an independent restore or disaster-recovery test.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env OS_PATCH_EPOCH=2026-12-17 docker compose -f docker-compose.yml -f docker-compose.oidc.yml -f .tools/live-compose.yml stop backend
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env OS_PATCH_EPOCH=2026-12-17 docker compose -f docker-compose.yml -f docker-compose.oidc.yml -f .tools/live-compose.yml up --no-deps --no-build --pull never --force-recreate --exit-code-from migrate migrate
PASS: backend stopped for maintenance; privileged Flyway validated prior migrations and applied the additive observation-order migration; migrate exited zero. Other persistent services were left intact.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env OS_PATCH_EPOCH=2026-12-17 docker compose -f docker-compose.yml -f docker-compose.oidc.yml -f .tools/live-compose.yml up -d --no-deps --no-build --pull never --force-recreate ml_service backend frontend
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-runtime/bin/python scripts/record_installation_upgrade.py --baseline reports/runs/phase6-local-upgrade/before.json --out reports/runs/phase6-local-upgrade/after.json
PASS: selected actual application image IDs, successful installed schema, unchanged protected service identities/mounts, identical ledger/immutable decision data and witnessed audit prefix. Historical rows retained the explicit unsequenced baseline. Mutable review fields are deliberately excluded; no retrospective knowledge order is invented.
.venv/Scripts/python.exe scripts/record_live_services.py --wsl --out reports/runs/phase6-local-upgrade/live-services.json
PASS: actual frontend/API health, OIDC discovery, loopback-only deployment, successful migration and unauthenticated-alert rejection. Not an authenticated login or model-effectiveness claim.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-browser/node-v22.20.0-linux-x64/bin/node --test frontend/tests/local-installation.test.mjs
PASS: explicit simulation/identity/run-specific path required; traversal/external-origin/unknown options rejected before reading credentials or mutating the installation.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env MULENET_BROWSER_FRONTEND_DIR=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-browser/frontend .tools/linux-browser/node-v22.20.0-linux-x64/bin/node frontend/scripts/verify-local-installation.mjs --allow-synthetic --username admin --out reports/runs/phase6-local-upgrade/live-browser.json
PASS: existing identity PKCE login, actual source manifest/CSP, healthy scoring, older-event causal evidence/reason, unchanged prior results, duplicate API submission, next sequence, authenticated SSE, rejected unauthenticated decisions/demo seed, desktop/mobile display and provider logout. Synthetic records deliberately remain. Screenshots visually inspected; no uncaught browser errors. This is not proof of distinct Kafka partition delivery or real fraud effectiveness.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-browser/node-v22.20.0-linux-x64/bin/node frontend/scripts/verify-local-installation.mjs --username admin --out reports/runs/phase6-local-upgrade/refused.json
EXPECTED FAILURE: exit one before credential read/traffic because --allow-synthetic is absent; fixed refusal message, no secrets printed.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-browser/node-v22.20.0-linux-x64/bin/node .tools/linux-browser/frontend/node_modules/eslint/bin/eslint.js --config frontend/eslint.config.js frontend/scripts/verify-local-installation.mjs frontend/tests/local-installation.test.mjs
PASS: probe and guard-test lint.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env PATH=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/linux-browser/node-v22.20.0-linux-x64/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin .tools/linux-runtime/bin/python scripts/record_frontend_tests.py --out reports/runs/phase6-local-upgrade/frontend-unit-tests.json
PASS: seven actual Node cases, unchanged source; normal CI command now discovers both client and live-probe unit files.
GitHub artifact 17087813313 download; Get-FileHash .tools/backend-advisory-0a8de7c.zip; structured advisory assertions and unchanged generated file copies
PASS: archive SHA-256 be174844d4038bfca5e0622507adad9406f6d6522369ad7db72e52dcd5f8947d matches provider metadata. Nonempty dependency inventory with no reported vulnerabilities; raw advisory/SBOM/retry files retained under reports/runs/ci-security-49993005148/.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-runtime/bin/python scripts/scan_image_archive.py --service frontend
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-runtime/bin/python scripts/scan_image_archive.py --service backend
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-runtime/bin/python scripts/scan_image_archive.py --service ml
PASS: all actual upgraded image identities, complete all-severity Trivy scans, SBOM/scan hashes, read-only archives, non-root scanner, no daemon socket and unchanged image during scan. No severity excluded. These receipts bind the measured images, not every future rebuild.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec .tools/linux-runtime/bin/python scripts/record_tests.py --phase security-python --out reports/security-python-tests.json
FAILED: collection stopped with six module errors caused by the local environment's missing numpy.f2py. The unchanged failed generated receipt is retained as reports/runs/phase6-local-upgrade/python-incomplete-runtime.json. Same locked NumPy version imports correctly in the actual ML image, whose distribution contains that module. No test pass or model fallback inferred from this failed attempt.
```

The subsequent fresh frozen-runtime and publication checks are recorded below
after execution. The local observer is not public deployment or signed publisher
attestation. Full primary GNN/topology/entity effectiveness, deployment-scale
load/monitoring and remaining documentation gates are not closed by this phase.

### Frozen Runtime and Publication Follow-up

```text
docker build --target dependencies -f ml_service/Dockerfile -t mulenet/ml-dependencies:local .
docker create --name mulenet-upgrade-uv-20261217 --entrypoint /bin/true mulenet/ml-dependencies:local
docker cp mulenet-upgrade-uv-20261217:/usr/local/bin/uv .tools/uv-linux
docker rm mulenet-upgrade-uv-20261217
.tools/uv-linux --version
PASS in WSL: recovered the already pinned installer from the cached dependency builder; only the owned stopped extraction container removed, no application container/volume removed. Reported installer matches the repository/CI pin.
env UV_PROJECT_ENVIRONMENT=.tools/upgrade-runtime .tools/uv-linux sync --frozen --all-groups --python /root/.local/share/uv/python/cpython-3.13.18-linux-x86_64-gnu/bin/python3.13
PASS in WSL: fresh environment from unchanged lockfile, no inherited system packages. Cross-filesystem hardlink warning explicitly used full file copies, not substitute dependency/model versions. The original incomplete environment was not presented as repaired or passing.
.tools/upgrade-runtime/bin/python scripts/record_tests.py --phase security-python --out reports/security-python-tests.json
FAILED in WSL: pytest reached execution but artifact Git-SHA calls were rejected by the Windows-mounted checkout's ownership check. Completed XML-derived receipt: 103 passed, 8 failed/error cases, zero skipped. Original final receipt retained as python-git-ownership.json only after terminal completion and count assertions; no earlier/still-running receipt was promoted.
env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet .tools/upgrade-runtime/bin/python scripts/record_tests.py --phase security-python --out reports/security-python-tests.json
PASS in WSL: 111 actual cases, zero failed/skipped, source unchanged, final recorder exit zero. Exact-workspace ownership trust applied only to this invocation, not a wildcard or global Git configuration change. Successful generated bytes retained as python-tests.json; both preceding failures remain separate. Existing upstream deprecation/export-trace warnings remain visible, not suppressed.
.tools/upgrade-runtime/bin/python -m mypy
PASS in WSL: configured strict core type gate.
docker run --rm -v /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet:/repo:ro -v /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/.tools/gitleaks-local:/output zricethezav/gitleaks:v8.30.1 dir /repo/reports/runs/phase6-local-upgrade --config /repo/.gitleaks.toml --redact --report-format json --report-path /output/receipts.json
FLAGGED in WSL: raw current-receipt scan found generic-key-shaped source digests, including the embedded console manifest. No clean-history result inferred. Added narrowly scoped Git-source proof for the exact live-browser manifest field; positive/negative rejection tests pass in the complete suite. This does not exclude a directory, trust hash shape alone, or classify other rules. Full committed-history acceptance remains separate.
PowerShell SHA-256 assertions over the successful Python receipt's recorded source entries
PASS: every recorded source digest still matches checkout bytes. Generated root/run copies retained unchanged. Hosted advisory/SBOM bytes also promoted unchanged; backend dependency declarations have not changed from the verified checkpoint.
.tools/agent-lint/bin/ruff.exe check ml_service scripts
.tools/agent-lint/bin/ruff.exe format --check ml_service scripts
.venv/Scripts/python.exe scripts/render_readme_metrics.py --check
.venv/Scripts/python.exe scripts/check_repo_hygiene.py
git diff --check
PASS: lint/format, generated metric tables, scoped repository hygiene and whitespace checks. Git emitted its existing line-ending normalization warnings; no unrelated files were edited or reverted.
```

Current app images and their upgrade-time source inventories are explicitly
bound to their measured receipts. Later test-only/tooling changes require their
own rebuilt CI images; the local receipt aggregation is not silently relabelled
as current-source or production approval. README performance tables remain
unchanged. The active project goal remains incomplete.

### Publication Scan and Independent Preview Keeper

The phase implementation and accepted source-bound evidence were committed as
`837897d`. The following full-history scan then tested actual Git objects rather
than trying to prove uncommitted source checksums. The later preview check
explicitly failed while Kafka was starting after WSL restarted between command
sessions. That failure is retained as `live-services-startup-failure.json`;
neither the earlier HTTP success nor the exited launcher PID was reused as a
continuous-availability claim.

```text
docker run --rm -v /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet:/repo:ro -v /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/reports:/reports zricethezav/gitleaks:v8.30.1 git /repo --config /repo/.gitleaks.toml --log-opts=--all --redact --report-format json --report-path /reports/runs/phase6-local-upgrade/gitleaks-history.json
RAW FINDINGS in WSL: scanner exited one with findings, not an empty clean report. Output retained unchanged.
env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet .tools/upgrade-runtime/bin/python scripts/triage_secrets.py --input reports/runs/phase6-local-upgrade/gitleaks-history.json --out reports/runs/phase6-local-upgrade/gitleaks-triage.json
PASS in WSL: zero untriaged findings; exact Git-object source-checksum verification and the existing narrow historical dispositions, including operator-attested provider rotation. No history rewrite, directory exclusion, severity waiver or independent provider-rotation claim.
./scripts/start_local_preview.ps1 -Out reports/runs/phase6-local-upgrade/preview-keeper-start.json
PASS in PowerShell 7: current-user Limited, hidden, on-demand managed task with bounded execution and no logon trigger or stored credentials. No application services, volumes or port bindings changed.
./scripts/start_local_preview.ps1 -Out reports/runs/phase6-local-upgrade/preview-keeper-duplicate.json
EXPECTED FAILURE: existing task refused without replacement or duplicate keeper.
./scripts/start_local_preview.ps1 -Stop -Out reports/runs/phase6-local-upgrade/preview-keeper-stop-test.json
./scripts/start_local_preview.ps1 -Out reports/runs/phase6-local-upgrade/preview-keeper.json
PASS: only the managed task stopped/unregistered, then deliberately recreated. Docker services/data were not stopped or removed by this helper.
./scripts/verify_preview_idle.ps1 -KeeperReceipt reports/runs/phase6-local-upgrade/preview-keeper.json -Seconds 90 -Out reports/runs/phase6-local-upgrade/preview-idle.json
PASS: actual unchanged WSL boot instance and running Limited/on-demand keeper across the generated observation interval. Verifier made no Linux calls during its sleep. No future uptime, absence-of-other-clients, host-sleep/logout or public-deployment claim. Keeper receipt/source digests are bound in the generated result.
./scripts/start_local_preview.ps1 -Hours 13 -Out reports/runs/phase6-local-upgrade/invalid-keeper.json
EXPECTED FAILURE: parameter bounds rejected excessive duration before task changes.
./scripts/start_local_preview.ps1 -Out ../outside-preview.json
EXPECTED FAILURE: report path outside workspace reports rejected before task changes or file writes.
Get-ScheduledTask and Export-ScheduledTask structured checks of the managed task
PASS: actual task remains Running/Limited; non-null object and XML trigger checks show no triggers. A naive array wrapper around a null trigger collection displayed a misleading count and was not accepted as a scheduled trigger.
.venv/Scripts/python.exe scripts/record_live_services.py --wsl --out reports/runs/phase6-local-upgrade/live-services-final.json
PASS after idle verification: complete running/healthy local stack, successful migration, actual console and JSON API/OIDC contracts, loopback boundaries and unauthenticated-alert rejection. Failed startup observation remains separate.
```

The keeper is intentionally left running for the local preview at
`http://localhost:3000/`; its finite task settings and cleanup command are in the
runbook. It is not a cloud deployment or an indefinite operating guarantee. The
older root security aggregation is now explicitly labelled historical because
its recorded input hashes do not certify the refreshed root reports. New source
still requires its own hosted checks. The project is not marked complete.

After committing the keeper implementation as `6b70828`, the same full-history
scanner was executed again with output `.tools/gitleaks-local/final-history.json`.
The same classifier was rerun with that exact input and output
`.tools/gitleaks-local/final-triage.json`: PASS, zero untriaged findings and a
matching input digest. Both generated outputs were copied unchanged over the
run-specific public scan/triage files. The earlier snapshot remains in the
preceding Git commit; neither scan's finding values were manually edited.
This recheck includes the committed keeper scripts and their receipts, not just
the earlier implementation checkpoint.

## Phase 6 Continuation: Isolated Demo Workflow (2026-12-19)

Branch `phase-6-demo-workflow` starts from published `6d61a3b`; `main` was not
silently replaced. Authoritative GitHub observations show that checkpoint's
Security workflow passed, while Verification failed only in public-site lint:
the browser helpers were missing browser globals in that separate lint config.
The scoped config fix was reproduced with the actual failing command, not an
ESLint exclusion. Whole-project completion remains explicitly open.

The new Make targets use a separate project, private generated credentials,
evaluated seeded candidates and source-verified images. Only its loopback
frontend is published; the original OIDC installation and database are not
reconfigured. An optional training-summary destination prevents this workflow
from overwriting the root training report. Missing models/dependencies, changed
source/configuration/artifacts and partial provisioning fail explicitly.

Commands below ran from the checkout. Linux commands use WSL root, the frozen
`.tools/upgrade-runtime/bin/python`, pinned Node under `.tools/linux-browser/`
and process-scoped exact-workspace Git ownership trust where needed. The Make
run also sets `UV_PROJECT_ENVIRONMENT=.tools/upgrade-runtime`,
`UV=.tools/uv-linux` and the explicit Python path; no alternative model/runtime
versions were substituted.

```text
git status --short --branch
git log -5 --oneline --decorate
git ls-remote --heads origin main phase-5-security phase-6-local-upgrade phase-6-demo-workflow
OBSERVED in separate commands: local Phase 6 follow-up, published parent present; original main preserved. This is branch state, not phase-completion evidence.
node --test frontend/tests/demo-probe.test.mjs
PASS: fixture origin/credential/simulation guards. The later complete generated frontend receipts include the bounded-readiness test.
node node_modules/eslint/bin/eslint.js --config eslint.site.config.js website scripts/*.mjs *.site.config.js tests/site.spec.js
FAIL before the fix: browser globals undefined in the live-installation and demo helpers. PASS after the exact-file browser-global configuration; no rule disabled.
.tools/upgrade-runtime/bin/python scripts/record_tests.py --phase demo-tools --out reports/runs/phase6-demo/tooling-tests.json ml_service/tests/test_demo_tools.py
PASS: original scoped safeguards, no failures/skips and unchanged source, as recorded in that generated receipt.
make UV=.tools/uv-linux PYTHON=.tools/upgrade-runtime/bin/python RUN_ID=local-20261219 DEMO_EPOCHS=2 demo
INTERRUPTED: the first nonterminal WSL attempt stopped during dependency setup. The persistent-terminal retry installed locked packages, then was deliberately stopped during generation when the shared training CLI's root-report side effect was found. Partial private files were preserved; no passing receipt inferred.
.tools/upgrade-runtime/bin/python scripts/record_installation_upgrade.py --out reports/runs/phase6-demo/existing-before.json
FAIL: a required original service was still starting after WSL restarted. Original failed receipt retained.
.tools/upgrade-runtime/bin/python scripts/record_installation_upgrade.py --out reports/runs/phase6-demo/existing-before-ready.json
PASS: fresh actual-service/data observation after readiness, not reuse of the failed observation.
make UV=.tools/uv-linux PYTHON=.tools/upgrade-runtime/bin/python RUN_ID=local-20261219-v2 DEMO_EPOCHS=2 demo
FAIL at first live probe: fresh training/evaluation, registry verification, image builds and ML verification passed, but the public API was not yet ready. Generated failed up/probe receipts retained separately; no fallback, threshold adjustment or manual metric edit.
make PYTHON=.tools/upgrade-runtime/bin/python RUN_ID=local-20261219-v2 DEMO_BROWSER=1 demo-verify
PASS once the same service was ready: actual login, healthy synthetic decisions, authenticated SSE, persisted results, unauthorized/analyst/CORS rejection, desktop/mobile browser and logout. This does not make the earlier first-start command pass. Screenshots revealed the need to wait for graph fit and reset page scroll before capture; that stricter check is in the subsequent probe.
make PYTHON=.tools/upgrade-runtime/bin/python RUN_ID=local-20261219-v2 demo-down
PASS: only the owned demo stopped; its database volume and all prior artifacts/receipts retained. Original OIDC project not targeted.
.tools/upgrade-runtime/bin/python scripts/record_tests.py --phase demo-python --coverage --out reports/runs/phase6-demo/python-tests.json
PASS for the recorded pre-readiness-fix source: complete suite, per-core-file coverage gate, no failures/skips, source unchanged. The subsequent source requires its own final receipt.
.tools/upgrade-runtime/bin/python -m mypy
PASS: configured strict core type gate.
.tools/upgrade-runtime/bin/python scripts/record_frontend_tests.py --out reports/runs/phase6-demo/frontend-final-tests.json
PASS: all discovered Node cases, including bounded readiness and fail-closed unexpected-service behavior; unchanged recorded source.
.tools/upgrade-runtime/bin/python scripts/record_tests.py --phase demo-tools --out reports/runs/phase6-demo/tooling-final-tests.json ml_service/tests/test_demo_tools.py
PASS: final safeguard suite includes missing Windows permission-tool rejection and scoped helper invocation; zero failures/skips and source unchanged.
./scripts/protect_demo_credentials.ps1 -Path <resolved owned demo private.env>
Initial Set-Acl provider attempts FAILED because they requested an unavailable system-audit privilege. Replaced with DACL-only filesystem APIs, without changing owner or SACL. Final actual helper PASS under both PowerShell 7 and stock Windows PowerShell; owner/SYSTEM-only DACL verified without reading credentials.
./scripts/protect_demo_credentials.ps1 -Path <resolved original .env>
EXPECTED FAILURE before any ACL update: original installation is outside the helper's exact demo-file scope.
Owner-only inheritable DACL application to the exact .tools/demo directory, followed by structured ACL assertions
PASS: Windows host prerequisite established before subsequent secret generation; no file bodies read, no original .env/service credentials changed. POSIX chmod alone was not treated as a Windows ACL guarantee.
node node_modules/eslint/bin/eslint.js .
An additional Linux attempt FAILED while make setup's npm ci was replacing node_modules. This was an overlapping local verification mistake, not a passing lint or a reason to alter dependency pins; a post-setup rerun is required.
.tools/agent-lint/bin/ruff.exe check ml_service scripts
.tools/agent-lint/bin/ruff.exe format --check ml_service scripts
.venv/Scripts/python.exe scripts/render_readme_metrics.py --check
.venv/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: lint/format and unchanged generated README tables; scoped hygiene is not a credential scan or production approval.
```

Final first-start, browser, shutdown/restart, source-bound regression and
publication results are appended after their actual acceptance commands finish.
The original model-effectiveness limitations are unchanged by this usability
workflow. New CI adds a real isolated-demo job with unconditional owned cleanup
and public receipts/screenshots only, never the private environment file.

### WSL Permission Boundary Follow-up

```text
make UV=.tools/uv-linux PYTHON=.tools/upgrade-runtime/bin/python RUN_ID=local-20261219-v3 DEMO_EPOCHS=2 demo
FAIL at credential-permissions before generation/training: Windows PowerShell inherited a conflicting module search path and could not autoload its Security module. Failed generated receipt retained; no permission check waived and no existing private file overwritten.
Windows PowerShell invoked directly from WSL with scripts/protect_demo_credentials.ps1 -Path <owned interrupted-run private.env>
PASS after constraining module lookup to that runtime's own Modules directory. Actual owner/SYSTEM DACL verified; the change is process-local, not a global PowerShell/Windows policy change. No execution-policy bypass or extra audit privilege requested.
make UV=.tools/uv-linux PYTHON=.tools/upgrade-runtime/bin/python RUN_ID=local-20261219-v4 DEMO_EPOCHS=2 demo
Fresh isolated retry uses a new run identifier and preserves the preceding failure. Completion is recorded below only after the actual command exits.
```

### Accepted Local Demo and Resumption (2026-12-22)

The final first-start report was written after the earlier tool session ended:
`demo-first-up.json` and `demo-first-probe.json` are unchanged copies of the
completed generated receipts, not rewritten metrics. The old command handle was
missing on resumption; Docker independently showed that this demo's containers
were now stopped. It was not assumed to remain running or silently regenerated.
The expired managed keeper was deliberately retired/restarted without changing
Docker data. An accidentally started verification against the stopped stack was
interrupted; its failed receipt remains `demo-verify-interrupted.json`.

```text
scripts/record_tests.py --phase demo-python --coverage --out reports/runs/phase6-demo/python-final-tests.json
PASS: final recorder exit zero, complete source-bound suite, no failed/skipped cases, no core file below the configured coverage gate. Exact counts/coverage are in the generated receipt; remaining upstream deprecation/export-trace warnings were not suppressed.
PowerShell structured comparison of every final Python receipt source digest against current checkout bytes
PASS: every recorded entry matches current source; this does not assert unlisted future files or production readiness.
scripts/record_frontend_tests.py --out reports/runs/phase6-demo/frontend-final-tests.json
PASS: actual Node cases, including bounded readiness; no skipped cases or changed source. Report binds the imported demo helper as well as the test files.
node node_modules/eslint/bin/eslint.js .
node node_modules/eslint/bin/eslint.js --config eslint.site.config.js website scripts/*.mjs *.site.config.js tests/site.spec.js
PASS in WSL after npm setup completed: complete frontend and the exact previously failing public-site command.
Structured YAML parse/assertions over .github/workflows/verification.yml
PASS: the isolated-demo steps have one execution form each; upload paths contain public reports/browser screenshots, not the private environment file. This is local structure validation, not hosted workflow execution.
scripts/demo.py up --allow-synthetic --run-id local-20261219-v4 --browser
PASS, final command exit zero: existing verified model/credential bytes reused, actual images rebuilt/verified and stopped isolated services restarted; bounded API readiness, healthy synthetic decisions, authenticated SSE, persisted results, negative role/origin/auth checks, real desktop/mobile browser and logout all pass. All graph nodes fit before screenshots, page scroll reset, no horizontal overflow or uncaught page errors. Final screenshots visually inspected. The original manifest digest is unchanged. This is local research usability, not accuracy or deployment-scale load.
make PYTHON=.tools/upgrade-runtime/bin/python RUN_ID=local-20261219-v4 DEMO_BROWSER=1 demo-verify
PASS, actual final exit zero: standalone Make target independently repeats the live/browser checks without bootstrap, retraining or a substitute prior receipt. The interrupted verification is retained separately.
scripts/record_installation_upgrade.py --out reports/runs/phase6-demo/existing-after-ready.json
PASS: current read-only original-installation observation. Structured comparisons against existing-before-ready.json separately assert identical immutable ledger/decision fingerprints and unchanged original service identities. This is preservation during separate-demo work, not another migration or a claim that no new audit entry could ever be appended.
PowerShell HTTP contract assertion against http://127.0.0.1:3001/api/v1/auth/config
PASS with authorized host network access: Windows reaches the actual explicit-demo frontend API, not only Linux loopback. No credentials sent/read.
scripts/record_live_services.py --wsl --out reports/runs/phase6-demo/original-live-services-final.json
PASS: original OIDC console/API/discovery, successful migration, loopback-only services and unauthenticated-alert rejection remain available separately. Not a fresh authenticated OIDC login claim.
```

The README's pending one-command-demo sentence is replaced only with the scoped
measured local result and real command. No performance table, operating point,
recovery claim or benchmark value was changed. The new browser/restart receipts
do not close full-network GNN/topology evaluation, observability/tracing,
production security or public full-backend deployment. Hosted acceptance and
publication/history scan results remain separate and are recorded subsequently.

### Source Commit and Publication Gate

Implementation/evidence commit: `d34bec53f552b048ac3bdd76fc35b9585638cbaf`.
Publication receipts are retained in a follow-up commit so their referenced Git
source objects remain reproducible; neither history nor a prior failure was
rewritten to manufacture a passing result.

```text
git commit -m "feat(reproducibility): provision an isolated verified research demo"
PASS: dedicated phase branch only; staged-path check excludes .env, .tools, artifacts and raw/generated data. Main unchanged.
docker run --rm -v <checkout>:/repo:ro -v <checkout>/reports:/reports zricethezav/gitleaks:v8.30.1 git /repo --config /repo/.gitleaks.toml --log-opts=--all --redact --report-format json --report-path /reports/runs/phase6-demo/gitleaks-history.json
RAW FINDINGS, scanner exit one: full committed history scanned, not a worktree-only or empty clean report. Exact raw results retained unchanged.
scripts/triage_secrets.py --input reports/runs/phase6-demo/gitleaks-history.json --out reports/runs/phase6-demo/gitleaks-triage.json
PASS, actual final exit zero: no untriaged findings. Existing exact Git-source checksum proof, reviewed historical dispositions and explicitly operator-attested provider rotation only; no new exception, weakened rule, history rewrite or independent rotation claim. Input digest is bound in the generated triage report.
docker volume inspect --format '{{.Name}} {{.CreatedAt}}' mulenet-demo-local-20261219-v4_postgres_data
PASS: restarted installation still uses the database volume created for its first run, not a recreated empty volume.
```

The branch is published for fresh hosted Verification/Security, including the
new real demo job. A local source gate does not assert those future jobs passed,
certify the metadata follow-up as a new hosted checkpoint or approve production
decisions. The public performance tables remain unchanged and the full project
goal remains active.

## Phase 5 follow-up: runtime patches and isolated candidate scans

The security run [51070889514](https://github.com/anmoliot/MuleNet/actions/runs/51070889514)
on `e1d2d5c` passed source/dependency and Java advisory checks but failed both
runtime scans. Verified GitHub ZIP digests before reading Trivy JSON; no ignore
rules or severity exceptions were added. The backend version follows the
[Apache Tomcat patch list](https://tomcat.apache.org/security-11.html).

```text
Get-FileHash .tools/ci-17552431639.zip; Get-FileHash .tools/ci-17552401641.zip
PASS: SHA-256 matched GitHub artifact metadata for backend and ML respectively.
python3 scripts/scan_image_archive.py --service backend (hosted)
FAIL: CVE-2026-118028 on tomcat-embed-core 11.0.27. Pin the whole Tomcat family to 11.0.30.
python3 scripts/scan_image_archive.py --service ml (hosted)
FAIL: CVE-2026-136270 and CVE-2026-146838 on glibc-2.44, glibc-2.44-locale-posix and ld-linux-2.44. Update the signed Wolfi package set from 2.44-r32 to 2.44-r34.
.tools/runtime/Scripts/python.exe -m pytest -q ml_service/tests/test_image_archive.py
PASS: 14 cases including non-default tag confinement, archive integrity, no scanner privileges, and candidate rejection by the default aggregate.
.tools/agent-lint/bin/ruff.exe check scripts/scan_image_archive.py ml_service/tests/test_image_archive.py
.tools/agent-lint/bin/ruff.exe format --check scripts/scan_image_archive.py ml_service/tests/test_image_archive.py
PASS: checks and formatting.
docker build --progress=plain --build-arg OS_PATCH_EPOCH=2026-12-22 -f backend/Dockerfile -t mulenet/backend:phase5-20261222 .
PASS: isolated image built. Docker packaging skips tests; not integration evidence.
docker build --progress=plain --build-arg OS_PATCH_EPOCH=2026-12-22 -f ml_service/Dockerfile -t mulenet/ml:phase5-20261222 .
Signed package install and image imports passed. Test changes made during this build require a fresh source-bound image check; no credit for the older context.
.tools/upgrade-runtime/bin/python scripts/scan_image_archive.py --service backend --tag phase5-20261222 --out-dir reports/runs/phase5-20261222 --cache-dir /tmp/mulenet-phase5-20261222-cache
Started on a resource-constrained WSL host. Full patched-source gate requires fresh hosted scans and verification, not a local tag alone.
```

## Phase 6 follow-up: clean-run dependency resolution and smoke review

The patched [Security run](https://github.com/anmoliot/MuleNet/actions/runs/51076019987)
passed both image jobs, including ML inventory/source checks and the unfiltered
scans, and source/dependency checks. These are hosted builds, not the installed
preview images. The earlier [Verification run](https://github.com/anmoliot/MuleNet/actions/runs/51070889535)
passed integration, public site, console and isolated demo but failed the
following gates. No thresholds, measured values or recipe hashes were edited.

```text
python3 scripts/accept_clean_checkout.py --dataset sim --run-id ci-clean-51070889535 --epochs 2 --allow-synthetic
FAIL: clean start, Make exit 2 at bench, Maven Central HTTP 429 resolving the parent POM before any benchmark tests. Clean-checkout artifact 17552998383 matched GitHub's SHA-256; inspected .tools/clean-checkout.log.
uv run --frozen --all-groups python scripts/eval_smoke.py --allow-synthetic --out .tools/ci/eval-smoke.json
FAIL on both hosted platforms: golden recipe differs. Source review: only training/experiment.py changed (optional report path for isolated demo).
.tools/runtime/Scripts/python.exe scripts/generate_smoke_candidates.py
PASS as candidates only: independent Windows runs agreed exactly. validate_golden and differences against previous Windows reference: same environment, no differences outside existing tolerance, not byte-identical to hosted reference.
.tools/upgrade-runtime/bin/python scripts/generate_smoke_candidates.py
FAIL: first Linux subprocess could not allocate memory during a Torch import on the mounted checkout. No reference accepted.
UV_PROJECT_ENVIRONMENT=/root/mulenet-phase6-20261222 .tools/uv-linux sync --offline --frozen --all-groups --no-install-project
PASS: isolated native runtime installed. WSL later stopped responding during concurrent image generation/scan; no local rerun or preview uptime inferred.
PyYAML safe_load(.github/workflows/verification.yml) with assertions on needs, !cancelled(), same-run key, exact ~/.m2/repository path, restore-only clean job and no fallback prefixes
PASS. Hosted job execution, including the unchanged Make chain, remains the acceptance check.
```

Request hosted reference candidates on both platforms via the existing commit
marker. Candidate generation is not acceptance and cannot replace a reviewed
comparison. Do not count the interrupted local scan as green.

## Phase 6 follow-up: accepted platform references and clean checkout

Downloaded artifacts 17555061839 and 17556080760 through the GitHub artifact
connector and checked each ZIP SHA-256 against GitHub's artifact metadata before
inspection. Each platform candidate reports two distinct successful executions;
the repo's `record()` validation confirmed equal measurements and current recipe
hash. The current commit was reviewed; each metric is within the original
reviewed golden's existing absolute/relative tolerance. No tolerance or metric
was changed by hand.

```text
.tools/runtime/Scripts/python.exe scripts/record_smoke_golden.py reports/runs/phase6-smoke-reference/eval-smoke-linux-a27385dddf9d44be9226737c03e1248b-1.json reports/runs/phase6-smoke-reference/eval-smoke-linux-a27385dddf9d44be9226737c03e1248b-2.json --replace-reviewed-reference
PASS: generated reports/golden/eval-smoke-linux-x86_64.json from two validated CI executions.
.tools/runtime/Scripts/python.exe scripts/record_smoke_golden.py reports/runs/phase6-smoke-reference/eval-smoke-windows-9076a9ece0ef49de92574ce6f42fd727-1.json reports/runs/phase6-smoke-reference/eval-smoke-windows-9076a9ece0ef49de92574ce6f42fd727-2.json --replace-reviewed-reference
PASS: generated reports/golden/eval-smoke-windows-x86_64.json from two validated CI executions.
.tools/runtime/Scripts/python.exe scripts/eval_smoke.py --allow-synthetic --out reports/runs/phase6-smoke-reference/windows-post-reference-check.json
PASS: compared, differences [], source unchanged.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured report JSON; no README metric was modified.
make DATASET=sim RUN_ID=ci-clean-51077386057 EPOCHS=2 ALLOW_SYNTHETIC=1 setup data train eval bench test lint
PASS on fresh hosted checkout (Python 3.12.3): exit 0; clean start; independent synthetic model/image provisioning verified; source unchanged. This is the simulator smoke path, not AMLworld or production approval.
Hosted verification job 157721123940: success. Hosted security run 51077386060: source/dependencies, NVD-backed Java advisory, backend image, ML image all success.
```

The regenerated goldens and retained evidence require one fresh hosted
Verification run on this commit. The complete AMLworld GNN/topology ablation,
public backend deployment, and remaining platform/observability requirements
are still open; this section does not mark the project complete.

## Phase 5 follow-up: refreshed image findings and JWT migration

The newest pre-migration Security run 51925519375 passed Java advisories and
source/dependency checks but not runtime images. Artifact ZIPs
17903880299 and 17902848159 were hash-verified against GitHub before inspection.
The refreshed backend image contained CVE-2026-142242 in JJWT 0.11.5. The ML
image contained CVE-2026-145112 and CVE-2026-146837 on the three pinned glibc
packages; their Trivy records specify fixed Wolfi revisions r37 and r38.

```text
Get-FileHash .tools/ci-17903880299.zip; Get-FileHash .tools/ci-17902848159.zip
PASS: both hashes matched GitHub artifact metadata.
.tools/runtime/Scripts/python.exe -S -c "read the two verified Trivy JSON files and list vulnerability id, package, installed/fixed version and severity"
FAIL evidence: backend JJWT 0.11.5 HIGH; ML glibc-2.44, glibc-2.44-locale-posix, ld-linux-2.44 at r34 have two MEDIUM findings, fixed through r38.
rg -n 'io\.jsonwebtoken|jjwt-' backend/pom.xml backend/src
PASS: no remaining source or POM references (rg exit 1 means zero matches).
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests SecurityBoundaryTest --out reports/runs/phase5-jjwt/security-boundary.json
FAIL before test phase: compiler found a checked Nimbus ParseException in replay claim access. No test result credited.
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests SecurityBoundaryTest --out reports/runs/phase5-jjwt/security-boundary-fixed.json
FAIL before test phase: test method did not declare Nimbus/Jackson checked exceptions. No test result credited.
.tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --tests SecurityBoundaryTest --out reports/runs/phase5-jjwt/security-boundary-final.json
4 tests passed, zero failed/skipped; build then failed the project coverage gate because only the focused class was selected. Not full Java acceptance.
$env:MULENET_TEST_MODEL_DIR='/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/artifacts/repro-phase6-drift-sim-temporal'; $env:MULENET_ML_TEST_IMAGE='mulenet/ml:local'; .tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --out reports/runs/phase5-jjwt/platform-tests.json
PASS: full Surefire suite, 15 tests, zero failed/skipped, BUILD SUCCESS, coverage gate passed, unchanged source; Testcontainers backend/ML/Kafka/Postgres/Redis integration exercised.
```

Updated `ml_service/runtime-packages.lock` to the signed package revisions
r38 after the verified scan. Nimbus is pinned to 10.9.1, the version observed
in the current backend SBOM. At the time of the original note, fresh hosted
Verification and Security runs were pending; final outcomes follow.

## Phase 5 follow-up: current-source hosted acceptance

Commit `1132d088567126e42e672d2007f2a56d9d6f3944` was pushed to
`phase-5-jjwt-migration`. Fresh hosted workflows completed successfully:
[Security run 51927762435](https://github.com/anmoliot/MuleNet/actions/runs/51927762435)
passed backend and ML runtime-image builds/scans, source/dependency/history
checks, and authenticated NVD-backed Java advisories. [Verification run
51927762426](https://github.com/anmoliot/MuleNet/actions/runs/51927762426)
passed clean-checkout acceptance, Java/Testcontainers integration, investigator
browser acceptance, isolated demo, public-site build, and Ubuntu and Windows
Python checks. `smoke-reference-candidates` was skipped because this push did
not request reference candidate generation; this does not affect the passing
clean-checkout smoke.

```text
git status --short --branch
PASS: phase-5-jjwt-migration at 1132d088; only three pre-existing untracked Windows smoke receipts remain.
git show --stat --oneline HEAD
PASS: fix(security): replace vulnerable JJWT and refresh Wolfi glibc; source, lock and test changes are committed.
Hosted Security 51927762435
PASS: runtime-images (backend), runtime-images (ml), java-advisories, source-and-dependencies; all conclusions success.
Hosted Verification 51927762426
PASS: investigator-console, python (ubuntu-24.04), python (windows-2025), isolated-demo, java-integration, public-site, clean-checkout-acceptance; all conclusions success. smoke-reference-candidates skipped by workflow condition.
$env:MULENET_TEST_MODEL_DIR='/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet/artifacts/repro-phase6-drift-sim-temporal'; $env:MULENET_ML_TEST_IMAGE='mulenet/ml:local'; .tools/runtime/Scripts/python.exe scripts/record_maven_tests.py --wsl --out reports/runs/phase5-jjwt/platform-tests.json
PASS: 15 tests, zero failures/skips, BUILD SUCCESS, coverage gate passed; Testcontainers backend/ML/Kafka/Postgres/Redis integration exercised.
```

The full-network AMLworld GNN/topology ablation, entity-disjoint generalization,
production-scale latency/capacity evidence, and operational backend deployment
remain incomplete. Green hosted checks establish only the checks named above.

## Phase 2 follow-up: full-network AMLworld GNN foundation

Added an AMLworld temporal graph path using every account and every USD edge in
each as-of window. The graph is time-causal, keeps payment-format edge data,
uses the existing edge-aware GATv2 model, fits the calibrator and threshold on
validation only, and binds the model, schema, data and generated evaluation
report through a safe artifact manifest. Neighbor and negative-seed sampling
are recorded as training/inference mechanics; they do not delete raw edges from
the graph. The report is compared with the aligned full-network XGBoost flow
baseline and retains the XGBoost fallback unless the preregistered low-FPR gate
passes on validation and untouched test data. This is not a claim that GNN
beats the baseline or that its serving latency is measured.

```text
.tools/runtime/Scripts/python.exe -m pytest -q ml_service/tests/test_amlworld_full_eval.py ml_service/tests/test_amlworld_gnn.py ml_service/tests/test_reproduction_commands.py
PASS: focused AMLworld graph, artifact, leakage, inference and reproduction tests.
.tools/runtime/Scripts/python.exe -m mypy
PASS: strict mulenet_core check; no issues found.
.tools/agent-lint/bin/ruff.exe check ml_service/eval/amlworld_full.py ml_service/eval/amlworld_gnn.py ml_service/tests/test_amlworld_gnn.py ml_service/tests/test_reproduction_commands.py scripts/reproduce.py scripts/aggregate_reports.py scripts/render_readme_metrics.py
PASS: all checks passed.
.tools/agent-lint/bin/ruff.exe format --check ml_service/eval/amlworld_full.py ml_service/eval/amlworld_gnn.py ml_service/tests/test_amlworld_gnn.py ml_service/tests/test_reproduction_commands.py scripts/reproduce.py scripts/aggregate_reports.py scripts/render_readme_metrics.py
PASS: 7 files already formatted.
.tools/runtime/Scripts/python.exe -m mypy
PASS: no issues found in 13 source files.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables still match generated reports; no GNN metric has been added before benchmark evaluation.
```

The full HI-Small and LI-Small temporal model training/evaluation has completed.
Generated report values are reproduced below; they are not manually edited.

```text
.tools/runtime/Scripts/python.exe scripts/reproduce.py train --dataset amlworld --run-id phase2-fullnet-gnn-20261226 --epochs 30
PASS: exit 0; trained HI-Small and LI-Small full-network GNN and aligned XGBoost flow bundles with safe manifests.
.tools/runtime/Scripts/python.exe scripts/reproduce.py eval --dataset amlworld --run-id phase2-fullnet-gnn-20261226 --epochs 30
PASS: exit 0; generated full-network temporal GNN and flow comparison reports for both source variants.
.tools/runtime/Scripts/python.exe scripts/reproduce.py eval --dataset amlworld --run-id phase2-fullnet-gnn-20261226 --epochs 30
PASS: exit 0; repeated evaluation accepted the same generated report bytes and verified artifact/report hashes.
.tools/runtime/Scripts/python.exe scripts/aggregate_reports.py
PASS: assembled measured report sections; production_approved=false; entity-split non-estimability retained.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py
PASS: rendered README tables and reports/readme-metrics.json from generated reports.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match generated JSON reports.
.tools/runtime/Scripts/python.exe scripts/record_tests.py --phase phase2-gnn --out reports/runs/phase2-fullnet-gnn-20261226/tests.json ml_service/tests
PASS: 128 passed, 0 failed, 0 skipped; source unchanged during the run.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: no findings; retired-root-path and README claim/link checks.
.tools/runtime/Scripts/python.exe scripts/check_unsafe_paths.py
PASS: 99 Python files checked; no unsafe deserialization paths found.
```

Evidence: [HI-Small GNN evaluation](../reports/metrics-amlworld-HI-Small-gnn-temporal.json),
[LI-Small GNN evaluation](../reports/metrics-amlworld-LI-Small-gnn-temporal.json),
and generated [HI-Small](../reports/ablation-amlworld-HI-Small-temporal.json) /
[LI-Small](../reports/ablation-amlworld-LI-Small-temporal.json) ablations.
HI-Small does not improve the selected low-FPR test recall over the aligned flow
baseline. LI-Small has a higher GNN point estimate at that operating point but
wide uncertainty and sparse positives. The reports select an evaluation-side
GNN path for LI-Small only; the online serving model is unchanged. No online
GNN latency, entity-disjoint generalization, typology result, cash-out lead time,
or production effectiveness is claimed. The same-seed repeated evaluation was
bit-identical on this Windows runtime; cross-platform model retraining remains a
separate known reproducibility limitation.

### Phase 2 Hosted Smoke Reference Refresh

The first hosted run on `e434f5843eaf210c4fb6b569a6ca4cfba9405d58` passed
Security and the Python suite on both platforms (128 passed, no skips, the
configured coverage gate passed), but `eval_smoke.py` correctly failed closed:
the source recipe no longer matched the old platform goldens after the AMLworld
evaluation modules changed. No golden tolerance was widened.

```text
.tools/runtime/Scripts/python.exe scripts/eval_smoke.py --allow-synthetic --record-only --out reports/runs/phase2-fullnet-gnn-20261226/eval-smoke-windows-1.json
PASS: recorded a non-accepting current-source Windows candidate.
.tools/runtime/Scripts/python.exe scripts/eval_smoke.py --allow-synthetic --record-only --out reports/runs/phase2-fullnet-gnn-20261226/eval-smoke-windows-2.json
PASS: recorded an independent non-accepting Windows candidate.
.tools/runtime/Scripts/python.exe scripts/record_smoke_golden.py reports/runs/phase2-fullnet-gnn-20261226/eval-smoke-windows-1.json reports/runs/phase2-fullnet-gnn-20261226/eval-smoke-windows-2.json --replace-reviewed-reference
PASS: both current-source Windows candidate measurements were identical; generated reports/golden/eval-smoke-windows-x86_64.json; candidate generation itself grants no acceptance credit.
.tools/runtime/Scripts/python.exe scripts/eval_smoke.py --allow-synthetic --out reports/runs/phase2-fullnet-gnn-20261226/eval-smoke-windows-verified.json
PASS: compared against the regenerated Windows reference; differences=[]; passed=true.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env .tools/linux-runtime/bin/python scripts/eval_smoke.py --allow-synthetic --record-only --out reports/runs/phase2-fullnet-gnn-20261226/eval-smoke-linux-1.json
FAIL: local Linux runtime is missing numpy.f2py during scipy/sklearn import; no local Linux candidate was recorded.
.tools/runtime/Scripts/python.exe scripts/record_smoke_golden.py reports/runs/eval-smoke-linux-f0b89747705e4756ac642bcee38558fc-1.json reports/runs/eval-smoke-linux-f0b89747705e4756ac642bcee38558fc-2.json --replace-reviewed-reference
PASS: imported two exact current-source candidates from hosted Linux job 161156528038; measurements agreed; generated reports/golden/eval-smoke-linux-x86_64.json. Candidate generation itself grants no acceptance credit.
```

Hosted Security run 52116414040 passed unfiltered runtime-image, source,
dependency/history and NVD-backed advisory jobs on the Phase 2 source. Hosted
Verification run 52116413976 passed Java integration, isolated demo, public-site,
investigator-console and clean-checkout jobs. Its two Python jobs failed only at
the stale smoke-reference recipe check after their tests and coverage steps
passed; its candidate job was skipped because that commit did not request it.
Follow-up Verification run 52118158553 passed both candidate jobs and Windows
Python; its Linux Python job used the pre-refresh Linux golden and failed at the
same fail-closed recipe check. Security run 52118158400 is still checking the
authenticated NVD advisory database. The next ordinary Verification run must
confirm both refreshed references before this phase is green. Final outcome:
see the current-source acceptance below.

### Phase 2 Current-Source Hosted Acceptance

Commit `964109b81881e9cd13781b682632949c9d448007` is pushed to
`phase-2-full-network-gnn`. Both current-source workflows completed successfully.

```text
GitHub Actions Verification run 52118700481
PASS: Python on Ubuntu and Windows, synthetic eval smoke against both reviewed platform references, isolated demo, public site, investigator console, Java/Testcontainers and actual-network latency benchmark, and literal clean-checkout Make acceptance all passed. smoke-reference-candidates was skipped by condition.
GitHub Actions Security run 52118700483
PASS: backend and ML runtime-image scans, source/dependency/history checks, and authenticated NVD-backed Java advisory scan all passed without severity exclusions.
```

This closes the Phase 2 full-network temporal AMLworld GNN implementation,
report generation, current-source Python/security checks, and clean-checkout
workflow acceptance. It does not establish entity-disjoint generalization,
per-typology or cash-out performance, online GNN serving latency, deployment
capacity, or production fraud effectiveness.

### Phase 3 GNN Worker Latency Follow-up

This follow-up is based on Phase 2 commit
`b94dfcf8e1969fb4b5ee5a4ed30277077c2b38bb`; hosted [Verification run
52121229248](https://github.com/anmoliot/MuleNet/actions/runs/52121229248) and
[Security run 52121229135](https://github.com/anmoliot/MuleNet/actions/runs/52121229135)
passed on that base. The new worker changes still require their own hosted checks.

The online GNN worker queues concurrent requests behind the isolated model
process within each request's hard deadline. Queue timeouts remain explicit
rejections; input/inference deadline failures terminate the worker and open the
circuit. The local measurement covers the worker request and 3-hop ego inference,
not ML HTTP or Kafka-to-SSE.

The preserved pre-change and post-queue raw receipts are in
[`reports/runs/phase3-gnn-serving-latency-20261227/`](../reports/runs/phase3-gnn-serving-latency-20261227/):
the first burst run rejected 197 of 200 calls under the immediate-lock behavior;
after bounded queueing the corresponding burst run rejected none. The final
canonical run below was then regenerated from the current benchmark source.

```text
.tools/runtime/Scripts/python.exe scripts/bench_gnn_model.py --models artifacts/repro-phase6-drift-sim-temporal --data data/generated/training-demo.json --allow-synthetic --requests 200 --out reports/latency-gnn.json
PASS: measured; data_provenance=synthetic; steady 200 successful / 0 rejected, p50/p95/p99=1.3450/1.6514/1.8903 ms; burst concurrency=8, 200 successful / 0 rejected, p50/p95/p99=10.2212/12.8337/13.5027 ms. See reports/latency-gnn.json for unrounded values, per-request outcomes, hashes and limitations.

.tools/runtime/Scripts/python.exe -m pytest -q ml_service/tests/test_gnn_deadline.py ml_service/tests/test_bench_gnn_model.py
4 passed, 4 warnings in 16.50s

.tools/runtime/Scripts/python.exe -m pytest -q ml_service/tests/test_serving.py
1 passed, 4 errors in setup: the Windows Python subprocess could not start `git rev-parse HEAD` (WinError 2); no serving assertion failed. Local full serving regression remains blocked by the missing Windows Git executable.

.tools/agent-lint/bin/ruff.exe check scripts/bench_gnn_model.py scripts/render_readme_metrics.py ml_service/gnn_deadline.py ml_service/tests/test_gnn_deadline.py ml_service/tests/test_bench_gnn_model.py
All checks passed!
.tools/agent-lint/bin/ruff.exe format --check scripts/bench_gnn_model.py scripts/render_readme_metrics.py ml_service/gnn_deadline.py ml_service/tests/test_gnn_deadline.py ml_service/tests/test_bench_gnn_model.py
5 files already formatted
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports
```

The benchmark emits PyTorch TorchScript deprecation warnings in this runtime;
they do not change the result and remain visible. Local full serving integration
acceptance could not be rerun because Windows Git is not installed/on PATH for
the Python fixture's `git rev-parse` call. Hosted verification for the previous
Phase 2 source passed; this follow-up still requires hosted checks. The generated
[worker report](../reports/latency-gnn.json) is synthetic, local and closed-loop;
the end-to-end GNN path and deployment-scale capacity remain open.

```text
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec env GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=/bin/false timeout 30s git -c safe.directory=/mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet push --set-upstream origin phase-3-gnn-serving-latency
error: unable to read askpass response from '/bin/false'
fatal: could not read Username for 'https://github.com': terminal prompts disabled
```

The commit is local only until the operator configures GitHub HTTPS credentials
in WSL. No token or password was requested or recorded.

The clean-checkout Verification job now runs a 100-request explicit-synthetic
GNN worker smoke against the model it just provisioned and writes
`reports/runs/ci-clean-${{ github.run_id }}/latency-gnn.json`, covered by the
existing run-directory artifact upload. This workflow change was syntax-checked
locally; hosted execution remains pending because the branch push is unauthenticated.

```text
.tools/runtime/Scripts/python.exe -c "import yaml; yaml.safe_load(open('.github/workflows/verification.yml', encoding='utf-8')); print('PASS: verification workflow YAML parsed')"
PASS: verification workflow YAML parsed

.tools/runtime/Scripts/python.exe scripts/bench_gnn_model.py --models artifacts/repro-phase6-drift-sim-temporal --data data/generated/training-demo.json --allow-synthetic --requests 100 --out reports/runs/phase3-gnn-serving-latency-20261227/latency-gnn-smoke.json
PASS: measured; steady 100 successful / 0 rejected; burst 100 successful / 0 rejected. Full generated measurements and hashes are in reports/runs/phase3-gnn-serving-latency-20261227/latency-gnn-smoke.json.
```

### Phase 5: Frontend Advisory Refresh

GitHub Desktop's bundled Git resolved the Windows manifest fixture and push
blockers above. No WSL credential changes were needed. The [worker branch
security check](https://github.com/anmoliot/MuleNet/actions/runs/52919010282)
failed at npm audit. Only transitive development packages changed: minimatch,
@isaacs/nonrecursive-glob-match and their brace-expansion dependency.

```text
git -c credential.helper=manager push -u origin phase-3-gnn-serving-latency
PASS: published 5ef1970. Verification 52919010202 and Security 52919010282 started.
.tools/runtime/Scripts/python.exe -m pytest -q --disable-warnings ml_service/tests/test_serving.py ml_service/tests/test_pipeline_benchmark.py ml_service/tests/test_gnn_deadline.py ml_service/tests/test_bench_gnn_model.py
PASS: 12 tests including real worker termination and explicit fallback (Windows Git on PATH).
npm.cmd --prefix frontend audit --json
FAIL: two moderate findings in transitive glob dependencies.
npm.cmd --prefix frontend audit fix --package-lock-only --ignore-scripts --no-fund
PASS: compatible lockfile updates, no force or severity filters.
npm.cmd --prefix frontend ci --ignore-scripts --no-fund
PASS: clean install; no advisories.
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run build:site
PASS: ESLint and both production builds, including generated site evidence.
.tools/runtime/Scripts/python.exe scripts/audit_frontend.py
PASS: exit_code=0, total=0; reports/npm-audit.json.
```

Hosted follow-up for `25796353629e459caae2277127d515faccbcf4e2`:
[Verification](https://github.com/anmoliot/MuleNet/actions/runs/52920262818)
and [Security](https://github.com/anmoliot/MuleNet/actions/runs/52920262816)
both completed successfully. This covers the worker and glob fixes, not the
subsequent network benchmark edits.

```text
GET /repos/anmoliot/MuleNet/actions/runs?branch=phase-5-glob-patches&per_page=3
PASS: Verification 52920262818 and Security 52920262816, both completed/success on 2579635.
```

### Phase 3: GNN HTTP and Kafka-to-SSE Probe

The [network report](../reports/latency-pipeline-gnn.json) uses the simulator,
an isolated Testcontainers stack and a test-only in-memory selection, not an
AMLworld model or a change to production selection. The [archived ledger and
receipts](../reports/runs/phase3-gnn-network/) include the cold-start failure.
Its diagnostic reported a hard deadline and degraded graph-tabular response;
the source changed during teardown and no measurements were accepted. An
interrupted warm run also provided no evidence. The final invocation below
passed with unchanged test sources and no skipped or degraded results.

```text
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker build -f ml_service/Dockerfile -t mulenet/ml:phase3-gnn-5ef1970 .
PASS: built isolated cold image. Docker did not capture Git revision metadata.
MULENET_TEST_MODEL_DIR=../artifacts/repro-phase6-drift-sim-temporal MULENET_ML_TEST_IMAGE=mulenet/ml:phase3-gnn-5ef1970 python scripts/bench_pipeline.py --wsl --allow-synthetic --model gnn --out reports/runs/phase3-gnn-network/latency-pipeline-gnn.json
FAIL: HTTP warmup; see cold-start-failure.json. No fallback counted as GNN.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker build -f ml_service/Dockerfile -t mulenet/ml:phase3-gnn-warm .
PASS: built isolated image with worker startup self-test; Git metadata warning as above.
$env:MULENET_TEST_MODEL_DIR = "../artifacts/repro-phase6-drift-sim-temporal"
$env:MULENET_ML_TEST_IMAGE = "mulenet/ml:phase3-gnn-warm"
.tools/runtime/Scripts/python.exe scripts/bench_pipeline.py --wsl --allow-synthetic --model gnn --out reports/latency-pipeline-gnn.json
PASS: BUILD SUCCESS, 3 passed, none skipped, source_unchanged_during_run=true. Signed HTTP and both committed account decisions over SSE checked on every request. See generated report for samples and intervals.
.tools/runtime/Scripts/python.exe -m pytest -q --disable-warnings ml_service/tests/test_serving.py ml_service/tests/test_pipeline_benchmark.py ml_service/tests/test_gnn_deadline.py ml_service/tests/test_bench_gnn_model.py ml_service/tests/test_platform_tools.py
PASS: 30 passed, 55 warnings. Includes raw and receipt SHA-256 checks and independent replay of the bootstrap summaries from the archived request samples.
.tools/agent-lint/bin/ruff.exe check ml_service scripts bench/gnn_service.py
.tools/agent-lint/bin/ruff.exe format --check ml_service scripts bench/gnn_service.py
PASS: lint and formatting.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: rendered from JSON, tables match and no hygiene findings.
.tools/runtime/Scripts/python.exe scripts/record_live_services.py --wsl --base-url http://localhost:3000 --out reports/runs/phase3-gnn-network/live-services.json
PASS: earlier local availability check, OIDC configured, anonymous alerts rejected. Not a login, uptime guarantee or deployment of the neural probe.
curl.exe -sS -I https://mulenet-public-7wuww3iyg-anmoliots-projects.vercel.app/
Observed redirect to Vercel SSO; no public backend exposure or access policy change.
```

These closed-loop timings exclude initialization and REST ingestion. Separate
graph-tabular and GNN runs are not a controlled performance comparison. Hosted
checks of the network branch are separate from the preceding security checkpoint.

### Phase 3: Frozen Entity Support

The previous [Verification](https://github.com/anmoliot/MuleNet/actions/runs/52988119524)
and [Security](https://github.com/anmoliot/MuleNet/actions/runs/52988119797)
workflows passed for `752ee4834b6df5a270e930ca06fc3ed45be0f276`, including the
clean-checkout chain, provisioned worker and actual network neural probe.
The following is new local evidence, not a claim about that hosted checkout.

```text
GET /repos/anmoliot/MuleNet/actions/runs?branch=phase-3-gnn-network&per_page=3
PASS: both completed/success on 752ee48; job steps checked via the runs' jobs endpoints.
.tools/runtime/Scripts/python.exe scripts/audit_amlworld_network.py --variant HI-Small --verify-entity
.tools/runtime/Scripts/python.exe scripts/audit_amlworld_network.py --variant LI-Small --verify-entity
PASS: both complete input hashes and original audits matched. Final-source repeat checked byte equality:
foreach ($variant in 'HI-Small','LI-Small') {
  $path = "reports/metrics-amlworld-$variant-entity.json"
  $before = (Get-FileHash $path).Hash
  .tools/runtime/Scripts/python.exe scripts/audit_amlworld_network.py --variant $variant --verify-entity
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  if ((Get-FileHash $path).Hash -ne $before) { throw 'Entity report changed' }
  Write-Output "Identical $variant $before"
}
Identical HI-Small D0F152F83E2C78731DDEA5F0E411821377B12760C05BA0BFE0545A7EEB5E19D6
Identical LI-Small 999C7A60D2C656534F1B9A57C406C28293C77867DA7C7B7A6E241786B9936143
.tools/runtime/Scripts/python.exe -m pytest -q --disable-warnings ml_service/tests/test_amlworld_network.py ml_service/tests/test_splits_no_leakage.py ml_service/tests/test_features_parity.py ml_service/tests/test_reproduction_commands.py ml_service/tests/test_reproducibility.py
PASS: 31 passed, 2 warnings. The command-routing fixture substitutes model fits, not the full-file count replay above.
.tools/agent-lint/bin/ruff.exe check scripts/audit_amlworld_network.py scripts/reproduce.py scripts/render_readme_metrics.py scripts/aggregate_reports.py ml_service/tests/test_reproduction_commands.py ml_service/tests/test_amlworld_network.py
.tools/agent-lint/bin/ruff.exe format --check scripts/audit_amlworld_network.py scripts/reproduce.py scripts/render_readme_metrics.py scripts/aggregate_reports.py ml_service/tests/test_reproduction_commands.py ml_service/tests/test_amlworld_network.py
PASS: corrected import ordering, all checks passed and all files formatted.
.tools/runtime/Scripts/python.exe scripts/aggregate_reports.py
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: assembled reports, rendered tables match measured JSON, no hygiene findings.
```

The [HI-Small](../reports/metrics-amlworld-HI-Small-entity.json) bound rules
out a supported whole-component split on these snapshots. The
[LI-Small](../reports/metrics-amlworld-LI-Small-entity.json) bound is inconclusive.
Both fixed test cohorts have no positive labels. No model was refitted or scored
on these cohorts, and entity performance remains null, not a zero score.

## Phase 8: Baseline dispositions and evidence checks

The [entity-support checkpoint](https://github.com/anmoliot/MuleNet/commit/c7833592d4a776b80a1f75be943c4194bc5dc8e5)
passed [Verification](https://github.com/anmoliot/MuleNet/actions/runs/52993157347)
and [Security](https://github.com/anmoliot/MuleNet/actions/runs/52993157350).
These hosted results predate the following local audit changes.

```text
GET /repos/anmoliot/MuleNet/actions/runs?branch=phase-3-entity-support&per_page=3
GET /repos/anmoliot/MuleNet/actions/runs/52993157347/jobs?per_page=100
GET /repos/anmoliot/MuleNet/actions/runs/52993157350/jobs?per_page=100
PASS: clean-checkout, Linux/Windows Python, Java, isolated demo, public site and console; optional smoke-reference-candidates skipped.
PASS: backend and ML runtime images, source-and-dependencies and Java advisories.
.tools/runtime/Scripts/python.exe -m pytest -q ml_service/tests/test_reproducibility.py ml_service/tests/test_features_parity.py ml_service/tests/test_splits_no_leakage.py ml_service/tests/test_models.py ml_service/tests/test_feedback.py ml_service/tests/test_serving.py ml_service/tests/test_reproduction_commands.py ml_service/tests/test_amlworld_network.py ml_service/tests/test_pipeline_benchmark.py
PASS: 53 tests, 163 warnings including deprecations and Torch tracing warnings.
.tools/runtime/Scripts/python.exe scripts/check_repo_hygiene.py
PASS: findings empty. Covers baseline IDs, allowed dispositions and local evidence links, not the truth of remediation claims.
.tools/agent-lint/bin/ruff.exe check scripts/check_repo_hygiene.py ml_service/tests/test_reproducibility.py
.tools/agent-lint/bin/ruff.exe format --check scripts/check_repo_hygiene.py ml_service/tests/test_reproducibility.py
PASS: initial lint launch blocked by approval service; retry passed. Both files already formatted.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: README tables match measured JSON reports.
```

No performance claims changed. The [audit](AUDIT.md#current-dispositions)
retains partial controls for historical credentials, privacy and broker
transport. This is not a blanket security sign-off.

## Phase 3: Scheduled arrivals and GNN single-pass scoring

The bounded preview and isolated benchmark are separate. No live image,
credential or data was changed by these Testcontainers runs.

```text
.tools/runtime/Scripts/python.exe scripts/record_live_services.py --wsl --base-url http://localhost:3000 --out .tools/ci/live-61244f0.json
PASS: local website and OIDC issuer available, health alive, anonymous alerts HTTP 401. Not a login test.
Get-ScheduledTask -TaskName 'MuleNetPreview-7ee17461c64a'
Start-ScheduledTask -TaskName 'MuleNetPreview-7ee17461c64a'
Get-ScheduledTask -TaskName 'MuleNetPreview-7ee17461c64a' | Select-Object TaskName,State
PASS: verified the existing single limited action and workspace description; Ready -> Running. Bounded WSL lifetime, not a public deployment.
$env:MULENET_TEST_MODEL_DIR = "../artifacts/repro-phase6-drift-sim-temporal"
$env:MULENET_ML_TEST_IMAGE = "mulenet/ml:phase3-gnn-warm"
.tools/runtime/Scripts/python.exe scripts/bench_pipeline.py --wsl --allow-synthetic --open-loop --model tabular_graph
PASS: Maven build, latency and policy tests, no skips. Scheduled samples include dispatch delay.
.tools/runtime/Scripts/python.exe scripts/bench_pipeline.py --wsl --allow-synthetic --open-loop --model gnn
FAIL: HTTP 503. Repeated with sanitized status diagnostics at unchanged rates: concurrency limit reported during HTTP burst. No percentiles accepted for either failed run.
.tools/runtime/Scripts/python.exe -m pytest -q --tb=short ml_service/tests/test_serving.py -k gnn_selected
INCONCLUSIVE: raising from the test double interrupted the test-client portal. Replaced with a call counter.
.tools/runtime/Scripts/python.exe -m pytest -q --disable-warnings --tb=short ml_service/tests/test_serving.py -k gnn_selected
RED: two anomaly calls for a single GNN decision. The selected GNN now returns its already calibrated component. Fusion remains a separate selection.
wsl --user root --cd /mnt/c/Users/Anmol/OneDrive/Desktop/MuleNet --exec docker build -f ml_service/Dockerfile -t mulenet/ml:phase3-single-pass .
PASS: built the isolated ML image including the runtime import check.
.tools/runtime/Scripts/python.exe -m pytest -q --disable-warnings --tb=short ml_service/tests/test_serving.py ml_service/tests/test_models.py ml_service/tests/test_gnn_deadline.py
GREEN: 14 passed, 166 warnings. The single-call test compares the served probability with the original ensemble prediction.
```

Archived [first failure](../reports/runs/phase3-open-loop/gnn-http-503.json)
and [instrumented repeat](../reports/runs/phase3-open-loop/gnn-concurrency-rejection.json).
The rejected runs remain evidence of overload on that image, not latency samples.

```text
$env:MULENET_ML_TEST_IMAGE = "mulenet/ml:phase3-single-pass"
.tools/runtime/Scripts/python.exe scripts/bench_pipeline.py --wsl --allow-synthetic --open-loop --model gnn
PASS: 3 Java tests, no failures or skips; unchanged test source. Same arrival rates and concurrency limit, no degraded decisions.
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py
.tools/runtime/Scripts/python.exe scripts/render_readme_metrics.py --check
PASS: updated and verified the README, architecture and report receipt from JSON.
.tools/runtime/Scripts/python.exe -m pytest -q --disable-warnings --tb=short ml_service/tests/test_pipeline_benchmark.py ml_service/tests/test_platform_tools.py ml_service/tests/test_reproducibility.py
PASS: 38 tests, 1 warning. Verified receipt and raw-ledger digests, recreated per-request timings and bootstrap intervals, and checked rejection of malformed schedules.
.tools/agent-lint/bin/ruff.exe check scripts/bench_pipeline.py scripts/record_maven_tests.py scripts/render_readme_metrics.py ml_service/tests/test_pipeline_benchmark.py ml_service/tests/test_serving.py ml_service/serving.py
.tools/agent-lint/bin/ruff.exe format --check scripts/bench_pipeline.py scripts/record_maven_tests.py scripts/render_readme_metrics.py ml_service/tests/test_pipeline_benchmark.py ml_service/tests/test_serving.py ml_service/serving.py
PASS: lint and formatting after wrapping one long condition.
GET /repos/anmoliot/MuleNet/actions/runs?branch=phase-8-audit-disposition&per_page=3
PASS: Verification 53108064110 and Security 53108064112 on 61244f0, not this subsequent benchmark change.
```

The [graph-tabular](../reports/latency-pipeline-open.json) and
[neural](../reports/latency-pipeline-gnn-open.json) measurements have
different image identities. Neither is evidence of deployment-scale capacity
or a controlled speed comparison.

## Phase 7: Website evidence refresh

Removed the obsolete statement that no full-network AMLworld performance was
measured. The static site now distinguishes temporal account evaluation from
unestimable entity results. It does not expose platform data or access.

```text
cd frontend
npm run build:site
node scripts/render-site-evidence.mjs --check
PASS: 9 source reports, matching public evidence and Vite production build.
Start-Process -FilePath node -ArgumentList @('node_modules/vite/bin/vite.js','preview','--config','vite.site.config.js','--host','127.0.0.1','--port','5174','--strictPort') -WindowStyle Hidden -PassThru
PASS: http://127.0.0.1:5174/evidence.json served both measured AMLworld variants.
node node_modules/eslint/bin/eslint.js --config eslint.site.config.js website scripts/*.mjs *.site.config.js tests/site.spec.js
PASS: no lint errors.
$env:SITE_BROWSER_CHANNEL = "chrome"
npm run test:site
INITIAL: 18 passed, 2 failed on desktop/wide image readiness. Scrolled visible images into view and awaited decode, retaining dimension assertions.
FINAL: 20 passed on desktop, mobile, narrow, tablet and wide, no retries or skips. Verified model recall and interval cells against original reports, malformed and unavailable evidence, retry, layout, image dimensions and selected-table contrast.
node scripts/package-site.mjs
node scripts/record-site-checks.mjs
PASS: 19 allowlisted public files, source unchanged, no failed measured contrast pairs. Not a complete accessibility certification.
curl.exe --head --silent --show-error --max-time 15 --output NUL --write-out '%{http_code}' https://mulenet-public-7wuww3iyg-anmoliots-projects.vercel.app/
HTTP 302 on the previous deployment. Current Vercel publishing access unavailable; no deployment or protection change.
```

See [public evidence](../reports/site-evidence.json), [build manifest](../reports/site-build.json)
and [local acceptance](../reports/site-acceptance.json). The older
[deployment receipt](../reports/site-deployment.json) is not evidence that the
new site was published.
