# Decisions

## ADR-000: Audit Before Modification
Status: Accepted for this execution.
Context: Repository claims are not tied to reproducible experiments.
Decision: Preserve the baseline and quote source evidence; do not load its pickles.
Consequence: Historical numbers are unverified claims, not baseline measurements.

## ADR-001: Recover Absent Workspace
Status: Accepted for this execution.
Context: The configured directory was absent and the original local state unavailable.
Decision: Clone the user-named GitHub remote, record its SHA, create a phase branch.
Consequence: No assertion is made that earlier uncommitted files were preserved.

## ADR-002: No Main Mutation Before Acceptance
Status: Accepted for this execution.
Context: The user requires separate phase branches/commits and a green main.
Decision: Keep main unchanged; layer each new phase branch on its accepted predecessor.
Consequence: Existing main CI health is unknown; phase acceptance is not main CI proof.

## ADR-003: Correct Suspicions, Do Not Amplify Them
Status: Accepted for this execution.
Context: Some requested audit suspicions differ from inspected source.
Decision: Record partial defenses, distinct metric cohorts and NumPy message passing.
Consequence: Seed authentication and entropy collinearity require qualified findings.

## ADR-004: Shared Reference Semantics Before Optimizations
Status: Accepted for the data foundation.
Context: Legacy train/serve features disagree and include future edges.
Decision: One strict event-time extractor; isolate entities before materialization.
Consequence: Large graph budgets fail explicitly; optimized Redis storage is later work.

## ADR-005: Quarantine Legacy Model Interfaces
Status: Accepted for the staged migration.
Context: Existing pickle models cannot consume the new feature schema safely.
Decision: Test a feature-only API and batch adapter; do not silently project into old models.
Consequence: Legacy application paths remain unsafe/unmigrated until Phase 2 replacement.

## ADR-006: Do Not Substitute Data for Blocked Benchmarks
Status: Superseded for acquisition by ADR-008; still prohibits substituted benchmark claims.
Context: CSVs/credentials are absent; user said they will provide inputs later.
Decision: Finish isolated foundation checks; do not replace primary benchmark evaluation with demo claims.
Consequence: Model/benchmark phases and overall acceptance remain incomplete.

## ADR-007: Balance and Clock Semantics
Status: Accepted for reference feature extraction.
Context: PaySim balances may describe outcomes; AMLworld clocks have no explicit timezone.
Decision: Use past-event balances only; treat simulation timestamps as a documented UTC clock convention.
Consequence: No current-transaction balance leakage or claim of real-world temporal availability.

## ADR-008: Public Versioned Benchmark Acquisition
Status: Accepted after successful supplier API/license checks and downloads.
Context: Public endpoints make account credentials unnecessary for the requested files.
Decision: Explicit public mode checks terms/visibility, pins provider versions and hashes bytes.
Consequence: Acquisition blocker is removed; data remain local and evaluation still must run.

## ADR-009: Safe Formats and Validation-Only Model Selection
Status: Accepted for candidate training; serving migration remains a later phase.
Context: Baseline pickles and hand-weighted pseudo-GNN cannot establish trustworthy scores.
Decision: Native XGBoost, allowlisted skops, edge-aware PyG/NeighborLoader and OOF validation stacking.
Consequence: Hash/schema mismatch fails; no implicit training, model substitution or synthetic data.

## ADR-010: Keep Non-Estimable Primary Results Visible
Status: Accepted; full-network primary evaluation remains open.
Context: Label-independent bounded AMLworld components contain insufficient future positives.
Decision: Publish class counts and null performance; never select cohorts/seeds using test labels.
Consequence: PaySim transaction performance cannot stand in for mule-topology generalization.

## ADR-011: Numerical Calibration Bounds
Status: Accepted after reproducing isotonic output beyond the unit interval.
Context: The installed interpolator emits a small float32 representation overshoot.
Decision: Share a narrow floating-point tolerance correction; record counts and reject larger violations.
Consequence: Valid probabilities without changing ranking, labels, frozen models or operating thresholds.

## ADR-012: Validation Determines the Serving Candidate
Status: Accepted for the candidate serving migration.
Context: Neither simulated split selected the GNN at the specified low-FPR operating point.
Decision: Keep graph-tabular as the selected path; retain GNN/fusion as measured ablations.
Consequence: Do not spend GNN latency or invent missing component values just to market a neural path.

## ADR-013: JDBC Decision Boundary and Durable Transport
Status: Accepted for the platform migration; acceptance remains test-gated.
Context: Legacy JPA controllers and consumers implement competing, non-atomic decision paths.
Decision: Isolate them in legacy; use Flyway plus a tenant-locked JDBC ledger, decisions, audit and outbox.
Consequence: Transport is at-least-once with business-key deduplication, not distributed exactly-once.

## ADR-014: No Automatic Bank Freeze or Feedback Promotion
Status: Accepted for a non-production research platform.
Context: False freezes are harmful and case status is not independently verified fraud evidence.
Decision: Bounded review holds, supervisory actions, appeals and independent cooled adjudication.
Consequence: No bank intervention, recovered-funds claim or automatic case-to-transaction label conversion.

## ADR-015: Generated Client Must Survive a Real Contract Check
Status: Accepted after the first real-stack test exposed empty request serialization.
Context: The old generator mishandles closed OpenAPI objects; its compile success was insufficient.
Decision: Use official OpenAPI normalization, a compatible Spring Boot patch and serialization regression tests.
Consequence: Strict server schemas remain intact; generated files are never manually patched.

## ADR-016: Retire Competing Legacy Execution Paths
Status: Accepted; historical migrations remain for non-destructive upgrades.
Context: Excluding unsafe controllers and pickle training paths by profile still leaves an accidental execution surface.
Decision: Remove retired Java/ML implementations and binary pickle bundles; quarantine legacy database tables from the runtime role.
Consequence: Old endpoints are intentionally unsupported; audit evidence remains anchored to the baseline Git revision.

## ADR-017: Separate Signing Purposes and Restrict Tenant Administration
Status: Accepted for the local research deployment, not a production identity certificate.
Context: A shared HMAC key enables cross-service forgery; an end-user-editable tenant claim defeats isolation.
Decision: Independent ML, stream and ingestion keys; issuer/audience/identity validation; admin-only Keycloak tenant attributes.
Consequence: Real OIDC signature checks and stream isolation tests are required; HTTP identity transport requires an explicit local-only override.

## ADR-018: Audit Official CPU Variants Explicitly
Status: Accepted; version advisory coverage and native binary provenance are separate checks.
Context: PyPI advisory tooling skips CPU-local framework versions, and an older framework constrained a vulnerable build dependency.
Decision: Use compatible official CPU/sampler wheels, pinned hashes, an upstream-release advisory mapping and independent image scans.
Consequence: Unknown skipped packages or unfinished scanners cannot be reported as a clean security result.

## ADR-019: Fail Test Receipts When Source Changes During Execution
Status: Accepted; functional assertions alone do not identify the tested snapshot.
Context: Long-running checks can overlap ongoing edits and otherwise produce misleading final-state acceptance claims.
Decision: Record pre-run source hashes and reject receipts whose post-run source differs; rerun the final snapshot.
Consequence: An intermediate BUILD SUCCESS or passing pytest output is insufficient when the receipt reports changed source.

## ADR-020: Retire Superseded Repository-Root Paths
Status: Accepted following the operator's repository-listing cleanup request.
Context: Duplicate pytest config shadows current settings; old launchers and notebook call retired code, and a deployment file embeds a provider credential.
Decision: Remove superseded root files; centralize configuration/docs; render README values from reports; add hygiene and deployment-secret gates.
Consequence: Old commands are unsupported; provider revocation remains required and historical claims remain only in baseline audit evidence.

## ADR-021: Strict Core Types and Fresh Evaluation Regression
Status: Implemented locally; cross-platform and hosted acceptance remain separately verified.
Context: Dynamic graph/model boundaries and environment-dependent tooling can hide regressions.
Decision: Require strict core typing, explicit lint, branch-aware coverage and fresh seeded training/evaluation against generated golden JSON.
Consequence: Missing dependencies or changed evidence fail; golden regeneration requires explicit review, never an automatic CI fallback.

## ADR-022: Explicit Reproduction Scope and Self-Contained Integration Fixtures
Status: Implemented; local execution evidence is separate from hosted CI acceptance.
Context: Independent scripts and locally prepared models do not establish a clean-checkout reproduction path.
Decision: Require a named dataset and explicit simulator opt-in, verify raw/supplier hashes, preserve immutable candidates and train CI fixtures before integration tests.
Consequence: Full-network AMLworld evaluation fails explicitly until implemented; research command success does not close end-to-end deployment, load or security gates.

## ADR-023: Measure Actual Network Decision Delivery
Status: Implemented with local Testcontainers evidence, not a production SLO.
Context: Model-only and amortized batch timings do not measure Kafka, persistence or investigator delivery.
Decision: Use a real HTTP SSE reader, signed Kafka input and per-transaction monotonic clocks ending after both committed account decisions; bootstrap individual request quantiles.
Consequence: Disclose closed-loop hot-account traffic and excluded ingress/network boundaries; fail degraded runs; never attribute graph-tabular timing to an unselected neural path.

## ADR-024: Bound Telemetry Labels and Preserve Correlation Context
Status: Local stage instrumentation; production collection and full OpenTelemetry tracing remain pending.
Context: Per-account or per-request metric labels leak identifiers and cause unbounded cardinality.
Decision: Use a fixed stage enum, success/error outcomes and framework-generated fixed histogram bounds; emit structured stage logs with scoped correlation IDs, not event bodies or credentials.
Consequence: Verify authenticated metric access and label bounds; restore worker correlation context; histogram instrumentation alone does not establish distributed tracing or a deployed dashboard.

## ADR-025: Bind Drift Monitoring to Training Evidence and Tenant Scope
Status: Implemented locally; production collection and drift-alarm calibration remain separate acceptance work.
Context: An offline drift function or production-derived baseline cannot establish monitored, leakage-audited distribution change.
Decision: Require a hash/schema-verified TRAIN-row reference, bounded tenant/model/reference-specific windows and authenticated tenant-filtered PSI/KS metrics with explicit readiness and expiry.
Consequence: Missing references require retraining; old artifacts remain archived; drift requests data review and controlled shadow retraining, never an automatic freeze, label or promotion.

## ADR-026: Isolate the Approved Public Website from the Fraud Platform
Status: Implemented as a separate static entry; provider deployment receipt records the actual target and retained access protection.
Context: Publishing a landing page must not expose the unfinished investigator UI, internal scoring endpoints or unsupported claims.
Decision: Build only the approved research website, generate displayed evidence from measured reports, label all illustrations, and upload a strict static-file allowlist to a separate Vercel project.
Consequence: No backend or private environment is deployed; customer testimonials and commercial plans are replaced by clearly attributed project principles and research setups; production platform acceptance remains open.

## ADR-027: Replace Substitute Investigator Data with Authenticated Contracts
Status: Local desktop/mobile browser acceptance passed; production identity/deployment acceptance remains incomplete.
Context: Retired UI contracts, stored credentials and generated fallback values could misrepresent actual decisions.
Decision: Use verified backend identity/roles, memory-only credentials, scoped header-based SSE and API-only evidence/review/policy/drift views; test against the actual stack.
Consequence: Missing or degraded data remains explicit; local real-Keycloak OIDC is separately tested with synthetic fixtures, but production identity and deployment remain unverified.

## ADR-028: Preserve Rejection Status and Full Browser Coverage
Status: Complete local viewport acceptance, broader backend regression and patched-lockfile browser recheck passed.
Context: Servlet sendError redispatch can hide guard statuses behind authentication, while skipping mobile mutations weakens acceptance.
Decision: Return fixed no-store JSON statuses directly; retain the login limit, honor bounded Retry-After in tests, and require both complete viewport flows without skips.
Consequence: Do not relax auth/firewall controls or substitute mocked APIs; use a same-VM Linux browser runtime when the Windows bridge is unavailable.

## ADR-029: Verify OIDC Through the Actual Serving Image
Status: Local Keycloak/Nginx browser acceptance passed; production identity and full Compose startup remain unverified.
Context: A passing demo login does not exercise PKCE, token subject mapping, provider logout, callback origins or the serving image's CSP.
Decision: Align exact loopback origins and callback paths, retain the basic subject scope and strict JWT validators, and exercise ephemeral Keycloak users through the manifest-verified non-root read-only Nginx image.
Consequence: Reject forged callback state and password grants without fallback; keep credentials ephemeral, preserve deployment protection and require explicit operator migration of existing realms.

## ADR-030: Preserve Vercel Deployment Protection
Status: Existing static-site production deployment verified; SSO gates its `vercel.app` aliases.
Context: The production aliases are covered by Vercel SSO, and disabling that protection would change the site's access policy.
Decision: Verify the deployed build and generated evidence through the authenticated Vercel path; leave SSO protection unchanged.
Consequence: Do not describe the site as publicly accessible; the owner must authorize a scoped protection or domain change before open public access.

## ADR-031: Keep Cross-Platform Smoke Tolerance Metric-Specific
Status: Superseded by ADR-036; retained as the historical decision, not the active comparison policy.
Context: Hosted Linux and Windows runs showed small CPU numeric differences in calibrated Brier/ECE metrics against a Windows-authored smoke golden.
Decision: Apply explicit tolerance overrides only to Brier/ECE; retain the strict default for ranking, thresholds, labels, and report structure.
Consequence: This is a synthetic smoke comparison tolerance, not model-performance evidence; hosted Linux must pass before the CI gate is considered green.

## ADR-032: Use Publicly Available Spring Security Maintenance
Status: Complete local stack/browser suite and backend dependency/image gates pass; hosted verification remains pending.
Context: The operator confirmed no licensed Spring repository access is available; Boot 3 patches cannot be reproduced from Maven Central.
Decision: Move to published Boot 4.1.3 and its managed Framework/Security/Tomcat versions; temporarily retain Boot's Jackson 2 compatibility module to preserve strict existing wire/audit contracts.
Consequence: Boot 3 compatibility is no longer claimed; require contract, authorization, real-stack, browser and dependency/image verification before release, and track removal of deprecated Jackson 2 support.

## ADR-033: Use a Supported Kafka Runtime and Explicit JDK Mitigation
Status: Local Kafka replay/idempotency/DLQ suite and backend advisory gate pass; no ACL/TLS or production-cluster certification.
Context: Dependency-Check flagged the managed client and Apache marks the old broker line unsupported; its published broker image also carries an affected Base64 intrinsic.
Decision: Pin client and test/Compose broker to public Kafka 4.4.0; apply Apache's portable -XX:-UseBASE64Intrinsics mitigation to the broker image while retaining KRaft.
Consequence: Re-run idempotency/DLQ/replay and load tests, retain internal-network limitations, and upgrade the broker JDK when a vendor-patched image is verified; see https://kafka.apache.org/blog/2026/11/19/mitigating-cve-2026-114938-java4shell-in-apache-kafka-deployments/.

## ADR-034: Audit Complete Network Splits Without Manufacturing Performance
Status: Complete-file HI-Small and LI-Small split audits generated; model evaluation remains open.
Context: Bounded component cohorts cannot establish full-network class balance or model effectiveness.
Decision: Stream the entire verified input through shared ingestion, match the seeded reference component/time split, and report topology and future-only class counts with performance null.
Consequence: Do not retune split assignment using held-out labels, sample raw edges or call feasibility a model result; temporal feature/model scaling remains required and entity metrics remain undefined for these fixed splits.

## ADR-035: Separate Nonsecret Digest Triage From Test Freshness
Status: Full-history findings reviewed; new or altered findings still block publication.
Context: Receipt source paths include Windows separators and frontend-relative names; some older receipts refer to earlier source versions and two OpenAPI metadata digests are unreproducible.
Decision: Verify actual same-path Git blobs with explicit path conventions and ancestry; give only the two immutable reviewed OpenAPI fingerprints a noncredential/no-test-credit disposition.
Consequence: Never infer a current passing test from source-digest triage; current-source checks stay separate, arbitrary hashes remain blocking and no credential or vulnerability waiver is introduced.

## ADR-036: Bind Retraining References to Measured Platforms
Status: Implemented; local and hosted acceptance must be evidenced separately.
Context: Repeated Linux measurements agree exactly but differ from the Windows reference, consistent with https://docs.pytorch.org/docs/2.14/notes/randomness.html.
Decision: Generate platform references only from independent, unchanged-source, bit-identical runs; bind them to normalized recipe hashes and exact runtime versions, and apply the strict default to every metric.
Consequence: Preserve legacy differences; collection is not acceptance, missing/mismatched references fail without fallback, and new source/runtime baselines require explicit review; cross-platform numerical equivalence is not claimed.

## ADR-037: Assemble a Signed, Minimal ML Runtime
Status: Current-source hardened-image, real-stack/browser and unsuppressed scan checks pass locally; hosted verification remains separate.
Context: Updated Debian ML images retain unresolved vendor advisories; a public prebuilt Wolfi image download failed and the Ubuntu candidate also retained findings.
Decision: Assemble an empty runtime root from public signature-verified Wolfi packages with a fingerprint-pinned signing key, exact OS inventory pins and frozen Python wheels; retain package metadata and no build tools in the final scratch image.
Consequence: This is a project-built runtime, not a vendor support contract; require copied-source/OS-lock identity smoke, complete real-stack tests and same-image scans, and review explicit lock refreshes without vulnerability suppressions.

## ADR-038: Refresh the Frontend Server Pin for Disclosed Advisories
Status: Patched-image isolated smoke, authenticated desktop/mobile browsers and unsuppressed scan pass locally; hosted acceptance is separate.
Context: Fresh hosted scanning exposed Nginx findings despite a distribution-package refresh; the old image pin still selected the vulnerable server release.
Decision: Use the official patched stable Nginx image with a registry-verified immutable digest and fresh package epoch, following https://nginx.org/en/security_advisories.html.
Consequence: Retain the failed-image scan; require same-image runtime, authenticated browser and all-severity scan evidence without suppressions before accepting or deploying the replacement.

## ADR-039: Make Clean-Checkout Application Provisioning Explicit
Status: Targeted checks and the complete native-Linux fresh-clone Make chain pass for the recorded source checkpoint; publication checks remain source-specific.
Context: The earlier Make receipt reused a local application image and an inherited test-model selection, so it could not prove those prerequisites were provisioned.
Decision: Derive the test candidate from the explicit run identifier, build and source-verify a run-specific ML image, and reject pre-existing candidates/images or inherited provisioning overrides in the clean recorder.
Consequence: Preserve historical receipts and vendor-cache limitations; short synthetic acceptance cannot substitute for primary-dataset training, full deployment or hosted verification.

## ADR-040: Verify Run-Isolated Checksum Receipts by the Same Git Proof
Status: Canonical-path and negative regression checks pass; full-history publication verification remains separate.
Context: Retained clean-run receipts contain source checksums flagged by the generic key detector, but the existing metadata verifier recognizes top-level reports only.
Decision: Admit only the bounded canonical reports/runs identifier shape, then require the same actual source SHA, Git blob/ancestry and finding-rule proof used for top-level receipts.
Consequence: No folder is ignored and no arbitrary hash is exempted; invalid paths, credential rules and unverifiable values remain blocking, and checksum triage gives no test credit.

## ADR-041: Keep Image Scanners Outside the Docker Trust Boundary
Status: Implemented; current-source local and hosted acceptance are recorded separately.
Context: A third-party scanner does not need daemon control to inspect an image; a Windows-mounted database cache also failed its required permission operation.
Decision: Export with the trusted Docker CLI, verify Docker/OCI config and layer digest links, then scan only the read-only archive using a digest-pinned non-root container with dropped capabilities and private native-Linux cache/output directories.
Consequence: Bind raw scan/SBOM hashes to the verified image and scanner source; fail on findings, missing coverage, stale identity or execution failure without filtering severities, and never let an older report supersede a failed archive scan.

## ADR-042: Retry Transient Maven Central Throttling Within a Bound
Status: Implemented in CI and the backend build; the next hosted run must verify behavior.
Context: Current published jobs failed before compilation/tests when Maven Central returned HTTP 429 resolving the Spring Boot parent; prior image evidence also showed stale Alpine SQLite packages.
Decision: Configure Maven Resolver to retry only its transient HTTP classes up to eight times with exponential delay starting at ten seconds and capped at two minutes; refresh the backend OS package upgrade step with a current build epoch and rescan its image.
Consequence: Persistent registry, dependency or advisory failures still fail acceptance; retries do not turn a missing/failed build into a passing test or suppress scan findings.

## ADR-043: Bind Retry Configuration to the Pinned Resolver Generation
Status: Real local Maven fault-injection checks pass; fresh hosted build and scans remain required.
Context: The pinned Maven 3.9 Resolver 1.9 uses connector-prefixed keys, not the newer transport-prefixed configuration, so ADR-042 did not change its default retry bound.
Decision: Share backend/.mvn/maven.config across local, CI and Docker builds; inject transient/persistent 429, 404 and 401 responses into real Maven with only test delays shortened.
Consequence: Recover only within the finite configured retry count; missing artifacts and authorization failures fail immediately, and no advisory/image acceptance is inferred from repository retry tests.

## ADR-044: Verify Both Explicit Resolver Property Namespaces
Status: Local real-Maven injection checks pass; the retained first hosted verifier failure remains evidence, not acceptance.
Context: The Docker build/scan passed after ADR-043, but the hosted verifier still observed default retry behavior under its independently supplied Maven runtime.
Decision: Configure equal finite bounds for Resolver 1.9 connector keys and Resolver 2.x transport keys; record the actual Maven runtime and test both using only shortened test delays.
Consequence: Each runtime must independently pass real response-count assertions; unknown behavior remains failing and older successful local receipts never replace a failed hosted result.

## ADR-045: Probe the Actual Local Website Boundary Without Credentials
Status: Existing local stack probe and negative port-conflict check pass; this is not installation or production acceptance.
Context: Windows port 8080 belongs to an unrelated application while the investigator frontend reaches its backend through the internal same-origin proxy.
Decision: Verify exact console, JSON API, OIDC issuer, loopback bindings, migration and unauthenticated-alert contracts; refuse redirects and record no credentials or response bodies on failure.
Consequence: Preserve the unrelated service, direct local users through the frontend origin and explicitly withhold model-freshness, login-workflow and public-deployment claims from this availability probe.

## ADR-046: Separate Observation Order From Event Time
Status: Reproduced before the fix; targeted and expanded complete local backend acceptance pass. Hosted/deployment acceptance remains separate.
Context: Account-keyed Kafka partitions cannot satisfy a tenant-global event-time watermark, so valid older events are currently dead-lettered.
Decision: Allocate immutable tenant-local observation sequences in the ledger transaction; score the observed prefix with event_time <= as_of, retain the maximum event-time frontier and stamp late arrivals without rewriting prior decisions.
Consequence: Historical migration rows retain an explicit unsequenced baseline, not invented arrival history; snapshots remain content-addressed, no future edge is admitted and global event-time completeness is not claimed.

## ADR-047: Observe Existing-Installation Upgrades Separately From Fixtures
Status: Local observation/refusal tests, data-preserving migration and existing-identity browser smoke pass; new tooling requires hosted acceptance.
Context: Passing ephemeral-stack tests and changing local image tags do not prove a running installation migrated or preserved its prior records and identity data.
Decision: Record immutable data fingerprints, audit prefix, protected container/mount identities and selected versus actual image IDs before/after a privileged additive upgrade; separately probe the actual console with explicit synthetic traffic and an existing local identity.
Consequence: Keep credentials private, preserve legacy knowledge boundaries and prior failed observations, and distinguish loopback usability from public deployment, artifact attestation, scan acceptance and model effectiveness.

## ADR-048: Bound the Independent Windows Preview Keeper
Status: Managed on-demand task creation, duplicate refusal and stop/restart checks pass; idle continuity and final HTTP checks are separate recorded observations.
Context: WSL restarted between agent command sessions, so a container restart policy and an exited background launcher PID did not establish a continuously reachable local preview.
Decision: Use a current-user Limited, hidden, on-demand Task Scheduler keeper with a finite execution limit, no logon trigger, no stored credentials and an explicit managed-task cleanup command; verify real boot continuity separately from service health.
Consequence: Preserve all data, unrelated tasks and loopback boundaries; make no guarantee through host sleep/logout or claim of public deployment, and never silently reuse a failed availability receipt.

## ADR-049: Isolate the Explicit Synthetic Demo From Existing Installations
Status: Fresh local Make/API/SSE, preserved-state restart, desktop/mobile browser and source-bound regression pass; hosted acceptance remains separate.
Context: The README's promised one-command demo was still missing, while the existing local installation contains identity data and preserved decisions.
Decision: Generate a separate project, private credentials, evaluated synthetic model registry and loopback frontend; refuse source/model/configuration drift and require actual authenticated seed-to-Kafka-to-ML-to-SSE decisions before reporting success.
Consequence: Shutdown preserves its database volume and cannot select an unrelated project; no real fraud effectiveness, OIDC, production security or public backend deployment is inferred from demo usability.

## ADR-050: Patch Scanned Runtimes Without Replacing a Live Preview
Status: Hosted image scans passed on 3b9e435; the later a095ee0 scan surfaced a JJWT HIGH and two Wolfi glibc MEDIUM advisories. Nimbus migration and the r38 update await fresh hosted verification.
Context: Hosted Trivy rejected embedded Tomcat and three Wolfi glibc-family packages even though the Java advisory job passed.
Decision: Pin the Tomcat patch family together via the Boot BOM and update all affected Wolfi pins together. Build distinct tags and require isolated scan output for any non-default tag.
Consequence: No finding filters or exceptions. Candidate receipts cannot satisfy the default gate; upgrades to running services still require their own data-preservation and browser checks.

## ADR-051: Reuse Maven Downloads Within One Workflow Run
Status: Same-run cache validation and literal clean-checkout Make chain passed on hosted commits aa12aff and a095ee0.
Context: The clean-checkout runner exhausted the existing bounded Central retry policy during parent resolution, although the Java integration runner resolved the same project.
Decision: Key only the Maven dependency repository by run ID and Maven inputs, restore on a separate clean runner after integration, and retain cold resolution on cache miss or integration failure.
Consequence: No project outputs, model, image, test results, Maven settings or broader cache keys are shared. A failed integration still fails verification and cannot skip clean acceptance.

## ADR-052: Use Nimbus for Compact HS256 Tokens
Status: Full local Java/Testcontainers suite and hosted unfiltered dependency/image/advisory scans passed on the phase-5 source.
Context: The refreshed SBOM scan reported CVE-2026-142242 in JJWT 0.11.5, with the advisory affecting releases through 0.13.0 and no fixed JJWT version present in the reviewed release source.
Decision: Remove JJWT and use the existing Spring Security Nimbus JOSE stack for signed compact HS256 tokens only. Retain exact issuer, audience, subject, tenant, clock and maximum-lifetime checks; expired ingestion replay verifies the original MAC and claims while normal ingestion rejects expired tokens.
Consequence: No JWE/compression parsing path is used. Hosted phase-5 Security and Verification workflows passed; later source/image changes require matching fresh scans.

## ADR-053: Evaluate the Full-Network AMLworld GNN Without Promoting It by Default
Status: HI-Small and LI-Small temporal GNN reports are generated and repeatable; hosted Phase 2 Verification and Security pass; online deployment and entity-generalization gates remain open.
Context: The legacy pseudo-GNN and component-only cohorts could not establish whether edge-aware message passing helps on complete AMLworld networks.
Decision: Evaluate a PyG edge-aware GATv2 on full temporal-window graphs, align test accounts and label horizons with the XGBoost flow baseline, select calibration/threshold on validation only, and report bootstrap uncertainty and limitations from generated artifacts.
Consequence: Keep the online serving model unchanged; the HI-Small comparison favors the flow baseline at the selected test operating point, while the LI-Small point estimate is uncertain and does not establish production superiority.

## ADR-054: Queue GNN Worker Requests Within a Hard Deadline
Status: Local worker tests and a synthetic, bundle-verified latency report pass; hosted and full-network GNN serving acceptance remain open.
Context: Immediate lock rejection made burst worker measurements mostly overload failures, while queueing without a deadline could leave callers waiting beyond the service budget.
Decision: Serialize inference through one isolated worker and apply each request's deadline to lock acquisition, worker readiness, queueing and inference; report rejected attempts separately from successful latency.
Consequence: The measurement covers local 3-hop worker inference and IPC only; it does not establish GNN HTTP/Kafka-to-SSE latency, open-loop capacity, production SLOs or model effectiveness.

## ADR-055: Measure Neural Delivery Without Promoting the Model
Status: Isolated synthetic experiment; production selection unchanged.
Context: The default simulator model is graph-tabular. The first isolated neural HTTP warmup hit the hard inference deadline and correctly returned a degraded fallback.
Decision: Warm the worker before signaling readiness. Mount a test-only factory that selects the verified GNN in memory and require matching, non-degraded model components on HTTP and both committed SSE decisions.
Consequence: The timed requests retain the ordinary deadline. Startup, real-world traffic, public deployment, comparative effectiveness and capacity are outside this closed-loop experiment.

## ADR-056: Preserve the Frozen AMLworld Entity Assignment
Status: Full-file integrity and class-balance replay with independent component support diagnostics.
Context: Empty positive test cohorts cannot establish recall, and changing the assignment after reading labels would bias evaluation.
Decision: Count positive account/time rows per whole component, bound the number of supportable partitions, and require exact replay of the original audit before publishing null performance.
Consequence: The bound can rule out a protocol but cannot validate an alternative split. A future study needs independent inputs or a prospectively specified protocol.

## ADR-057: Separate Baseline Findings From Current Dispositions
Status: Research checklist and repository hygiene gate.
Context: Historical quotations are necessary for reproducibility but describe retired code as well as still-relevant risks.
Decision: Preserve the original table and require one current disposition with rationale and local evidence per baseline ID. Distinguish retirement from a tested replacement.
Consequence: A green traceability check cannot close a partial control or promote a model. Operational claims still require independent evidence.

## ADR-058: Time Every Scheduled Arrival
Status: Local synthetic load experiment; closed-loop baselines retained separately.
Context: A fixed worker pool can hide waiting time when slow requests prevent the load generator from issuing new work.
Decision: Pre-schedule a finite wave with a worker slot per arrival. Keep due, dispatch and completion offsets, count dispatch delay, and reject missing, degraded or inconsistent samples.
Consequence: The burst is a short higher-rate wave, not a simultaneous send or a sustained-capacity test. Client scheduling and transaction preparation are inside the measured boundary.

## ADR-059: Publish Cohort-Aligned AMLworld Evidence
Status: Local static build and browser acceptance; new Vercel deployment unverified.
Context: The public evidence download still described full-network temporal evaluation as unmeasured.
Decision: Require matching input hashes, test counts and positive counts for each model pair. Show the selected-threshold recall and label any exact binomial interval replacing a degenerate bootstrap interval.
Consequence: Entity test performance remains null. Changed entity support or absent metrics stop generation for review. A local build receipt does not replace a provider deployment receipt.
