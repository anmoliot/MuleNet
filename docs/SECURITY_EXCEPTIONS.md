# Security Findings and Exceptions

This file is a triage ledger, not a clean-scan certificate. Current counts and
tool outcomes come from reports/*.json. Unknown findings block the gate. Do not
exclude whole source trees or silently ignore a scanner/network failure.

## Verified Hosted Checkpoint

[Security](https://github.com/anmoliot/MuleNet/actions/runs/49993005148) and
[Verification](https://github.com/anmoliot/MuleNet/actions/runs/49993005215) both
pass for `0a8de7c`, including full-history/source/dependency checks, runtime and
frontend image scans, authenticated-boundary acceptance and the NVD-backed Java
advisory scan. The earlier missing-key and repository-throttling failures below
remain historical evidence, not current blockers at this checkpoint. The
[unchanged hosted Java advisory evidence](../reports/runs/ci-security-49993005148/)
is retained; the execution log records its verified archive checksum. This does
not waive future findings, attest an artifact publisher or certify newer code,
the current local images or production deployment. The local data-preserving
upgrade and browser receipts prove different, explicitly scoped properties.

The newer phase-5 commit `1132d088567126e42e672d2007f2a56d9d6f3944` also has
fresh green [Verification](https://github.com/anmoliot/MuleNet/actions/runs/51927762426)
and [Security](https://github.com/anmoliot/MuleNet/actions/runs/51927762435)
runs. Both actual runtime images were rebuilt from that source and scanned at
all severities; source/dependency/history and authenticated NVD-backed Java
advisory jobs passed. Verification includes the clean-checkout Make acceptance,
Java/Testcontainers, browser acceptance, and cross-platform Python checks. The
commands and outcomes are recorded in [CHANGELOG_AGENT.md](CHANGELOG_AGENT.md).
This is current hosted evidence, not production approval or a publisher signature.

## Historical Credentials

The full-history Gitleaks scan found a public default signing key in an older
environment example, legacy signer and old test configuration. Those exact
historical fingerprints are retained in scripts/triage_secrets.py with status
historical_default_retired_rotate_existing_installations. The legacy signer and
credential initializers are removed, new keys/passwords are independently generated,
and the active JWT decoders do not use the historical key. Git history is not
rewritten. Existing operators must revoke old sessions/users, rotate their old
signing/service/DB/IDP credentials and review access logs; external installations'
rotation has not been verified from this local checkout.

Generated source_sha256 receipt entries also trigger the generic API-key rule.
The triage script verifies their values against actual source blobs at the
scanned commit or that same path's ancestry, with explicit Windows separators,
frontend-relative paths and checkout line-ending handling. An ancestor match
only proves a checksum is not a credential; it does not make a stale receipt
current. Current test-source freshness is checked independently. This is not a
global exception for anything resembling a hash.
See the raw redacted history scan and generated triage report. No unredacted
secret is copied into this ledger or public report.

The same Git-blob proof also covers canonical `reports/runs/<run-id>/*.json`
receipts, using the reproduction command's bounded run-identifier syntax. No
directory is excluded from scanning. Traversal, arbitrary/deeper directories,
non-checksum rules and unverifiable values remain blocking; a run folder or a
hash-shaped value alone never earns a disposition. This triage grants no test
credit and does not make an older receipt current.

The existing-installation `live-browser.json` receipt additionally embeds the
served console manifest under `console_source_sha256`, with frontend-relative
paths. Only that exact receipt name/map shape receives the corresponding
frontend prefix. Its generic-key findings still require a matching actual Git
source blob at the recorded revision or path ancestry; wrong fields, different
source bytes, traversal/absolute paths and other rules remain blocking. This is
checksum verification, not acceptance of a login or test outcome from metadata.

## Runtime Dependency Remediation

The first locked-runtime audit found JWT and build-tool vulnerabilities. Updating
the JWT pin is straightforward. The old PyTorch release constrained setuptools
below its fixes; the replacement uses an officially available ABI-matched sampler
and a PyTorch release without that cap, not an incompatible dependency override.
The newest framework release lacked the required published sampler wheel at the
time of the check and was not silently used. Fixed pins require the complete
model/export/serving test suite and a fresh audit before acceptance.

pip-audit does not index the CPU-local PyTorch wheel version as a PyPI release.
That skipped row is not a clean result. The gate must additionally audit the
corresponding upstream release and record the distribution mapping; image scans
and official wheel provenance cover different concerns. Missing binary advisory
coverage must remain explicit rather than disappearing from a count.

## Open Boundaries

### Historical Provider Credential: Operator-Attested Rotation

Root cleanup found a literal Neo4j provider password in the retired Render
deployment definition. The file is removed; the value is not reproduced here and
was not used to access the provider. The default secret scanner missed this
deployment-list shape. An explicit Gitleaks rule now detects it in the full
history and has positive/negative tests.

Operator attestation (2026-12-07): historical Render provider credential rotated.
The repository owner confirmed the rotation in the provider dashboard. This is
an operator attestation, not independent provider API evidence; review access
logs and rotate any reused secret as appropriate. The exact historical Gitleaks
fingerprint remains visible in the generated report and is classified only
when this attestation is present. New or changed findings continue to block the
gate. Source deletion does not remove public history. Coordinated history
cleanup needs separate authorization after revocation.

### Public Spring Upgrade: Local Verification Passed

The operator clarified that no licensed Spring repository access is available.
The effective Linux Maven settings contain no authenticated enterprise repository.
ADR-032 explicitly changes the baseline to publicly available Spring Boot 4,
using its managed Framework, Security and Tomcat dependencies. The migration's
contract, privacy, policy and negative security suite passes. The complete local
real-stack/demo/OIDC browser run, current backend image scan and refreshed
Dependency-Check also pass after Kafka and vendor OS package remediation.
Complete hosted verification and remaining evaluation/deployment gates still block release approval.
Boot 3 compatibility is no longer claimed. Jackson 2 compatibility is temporary
and requires a separately tested wire-contract migration; it is not an advisory
waiver. See the [official migration guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide).
The earlier advisory evidence distinguished OSS
fixes on the newer major line from enterprise fixes on the existing line:
[XsltView](https://spring.io/security/cve-2026-47884/) and
[SSE view fragments](https://spring.io/security/cve-2026-47890/).
The current JSON REST/SSE path does not render XSLT or view fragments; that does
not resolve every other Spring advisory or justify a blanket suppression.

### Container Distribution Remediation: No Advisory Waiver

The earlier updated Debian image retained unresolved vendor findings; those raw
reports remain in Git history and were never accepted as clean or excluded by
severity. The [Ubuntu experiment](../reports/runs/trivy-ubuntu-candidate-20261209.json)
also retained findings and was not adopted. Public Wolfi prebuilt-image downloads
failed; no authentication restrictions were bypassed.

ADR-037 instead assembles a minimal project-owned runtime from Wolfi's openly
available, signed packages, with a pinned public signing-key fingerprint and
an exact generated OS inventory. Debian/Alpine builders and package tools do
not enter the final scratch image. Package metadata is preserved for scanning.
The [isolated candidate scan](../reports/runs/trivy-ml-wolfi-candidate-20261209.json)
passed without severity exclusions or an ignore file; that candidate result
alone is not acceptance for a different source/image identity.

Current acceptance requires [the actual image scan](../reports/trivy-ml.json),
the copied-source/OS-lock [image smoke](../reports/ml-image.json) and complete
real-stack/browser checks. The aggregate gate binds scan and smoke identities,
rejects stale source or inventory-collection receipts, and continues to fail
for every unresolved finding. No organization risk exception or production
approval is introduced. Update package pins deliberately and repeat the full
checks; an older image report cannot cover a changed runtime.

The current local receipts satisfy that gate. The image smoke was repeated and
the actual ML image rescanned after a fresh advisory-database download; no
severity filter or ignore file was applied. See the generated
[aggregate result](../reports/security-gate.json), not the isolated candidate
scan. Fresh hosted Security run 51927762435 rebuilt the current-source backend
and ML images after updating the flagged JJWT dependency and three pinned Wolfi
glibc packages. Both unfiltered Trivy jobs passed, as did Java advisories and
source/dependency/history jobs. This is the hosted result for
`1132d088567126e42e672d2007f2a56d9d6f3944`; a future source or image change
requires another matching scan.

### Investigator Frontend Image

The frontend base's Alpine packages initially had vendor-fixable advisories.
The Dockerfile now refreshes packages from the configured signed vendor
repositories, with an explicit OS_PATCH_EPOCH cache invalidator. The rebuilt
image passes the [non-root/read-only smoke](../reports/frontend-image.json) and
the [raw Trivy scan](../reports/trivy-frontend.json) reports no vulnerabilities
in its scanned scope. The aggregate gate requires the scan image identity to
match the smoke-tested image, and CI scans the actual built frontend image.
This is not a waiver, production approval or a guarantee about unknown flaws.
Refresh the patch epoch and rerun both checks for subsequent image builds.

The later hosted verification run for `e68baf9` failed its frontend image scan.
A fresh local scan of the previous image reproduced Nginx findings in the
[retained refresh report](../reports/runs/trivy-frontend-refresh-20261211.json).
Updating Alpine packages alone did not replace the pinned vulnerable Nginx
release. The Dockerfile now pins the official patched Nginx image by immutable
digest, following the [maintainer advisories](https://nginx.org/en/security_advisories.html).
The replacement image passes the same isolated runtime smoke and an unsuppressed
all-severity scan; authenticated browser and hosted acceptance must also match
that replacement. Prior clean results remain historical evidence, not a reason
to suppress newly disclosed findings.

### Scanner Reliability

Current image scanning uses `scripts/scan_image_archive.py`, following the
[upstream archive input interface](https://trivy.dev/docs/latest/guide/references/configuration/cli/trivy_image/).
Only the trusted Docker CLI exports and inspects the local image. The scanner
container receives its archive read-only and private writable cache/output
directories, not the Docker socket or repository. Its non-root runtime has a
read-only filesystem, dropped capabilities and no-new-privileges. Native-Linux
temporary storage is required; a prior Windows-mounted cache failed `chmod`,
which was recorded as a scanner failure rather than a clean result.

The verifier checks Docker/OCI digest links and layer bytes before scanning.
Because containerd can identify an image by its index while Trivy reports its
config digest, a generated `image-scan-*.json` receipt binds both identities,
the raw report/SBOM hashes and the scanner source. The gate rejects mismatches,
findings, unsuccessful execution and stale inherited reports. This changes the
scanner's access, not vulnerability policy; no severity or advisory is excluded.

The later clean-provisioning publication's
[Verification](https://github.com/anmoliot/MuleNet/actions/runs/48934748747) and
[Security](https://github.com/anmoliot/MuleNet/actions/runs/48934748731) workflows
failed on Maven Central HTTP 429 while resolving the parent POM, before Java
compilation/tests and the backend image build. Their other jobs passed,
including Java advisories, ML image scanning and full-history secret triage.
Those partial outcomes are not a green publication gate; a later run must pass
the full workflows without treating dependency-download failures as test passes.

The image report repeats the Python base image's public GPG fingerprint, which
Gitleaks flags as a generic API key. The triage script accepts only that exact
public fingerprint in the parsed image environment/history fields, backed by the
[official Python image Dockerfile](https://github.com/docker-library/python/blob/master/3.13/slim-trixie/Dockerfile).
Other fields, paths or values still block publication. This is not a secret-key
exception and does not suppress any vulnerability finding.

The initial backend Trivy attempt exhausted its default deadline during its first
Java database download. A retry uses the completed cache and a longer bounded
timeout. No empty report was substituted. OWASP Dependency-Check's newer release
rejected an absent NVD key despite anonymous NVD requests working; the pinned
compatible scanner is used instead of inventing credentials or claiming a scan
ran. See [the upstream regression](https://github.com/dependency-check/DependencyCheck/issues/8715).

Hosted GitHub Actions have not run merely because workflow files exist. The
single-node Compose Kafka transport is internal, not a production TLS/ACL/HA
configuration. Full data-principal erasure, external audit-head witnessing,
production artifact attestation and operating-organization identity/retention
approval remain deployment responsibilities. Do not enter real bank customer
data or execute real-world adverse actions based on this research installation.

## Historical Receipt Metadata That Cannot Validate a Run

Full-history review found two immutable generic-key findings in commit
`024f3c893bf77154b2470ba5b989e72154a524a2`: the
`contracts/ml-openapi.json` entry in `reports/platform-tests.json` at its recorded
line and the same source entry in `reports/pipeline-bench-tests.json`. Their
reported digests cannot be reproduced from the committed contract or its path
history. No old test or latency acceptance is granted from those hashes.

The exact fingerprints are reviewed as historical report metadata, not active
credentials: the entries are inside the test recorder's source-digest map, not a
signer, environment or authentication configuration. The classifier additionally
requires those immutable commit/path/rule/line fingerprints and the exact source
field shape. It does not claim cryptographic source verification for these two
entries and does not accept new, moved or changed findings. They are explicitly
labelled `reviewed_historical_openapi_digest_not_credential_no_test_credit` in
the generated triage report. Current real-stack and clean-clone receipts supply
separate fresh evidence. This narrowly reviewed metadata disposition is not a
credential-rotation waiver, a historical test repair or production approval.
