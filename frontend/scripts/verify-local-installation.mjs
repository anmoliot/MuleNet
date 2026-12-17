import assert from "node:assert/strict";
import { createHash, randomUUID } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, isAbsolute, relative, resolve } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import { consoleSources } from "./build-console-manifest.mjs";
import { decisionRecord } from "../src/platform/client.mjs";

const root = fileURLToPath(new URL("../../", import.meta.url));
const base = "http://localhost:3000";
const issuerOrigin = "http://localhost:8081";

export function options(argv) {
  const values = {};
  for (let i = 0; i < argv.length; i++) {
    const key = argv[i];
    if (key === "--allow-synthetic") values.allow = true;
    else if (["--username", "--out"].includes(key) && argv[i + 1] && !argv[i + 1].startsWith("--")) {
      values[key.slice(2)] = argv[++i];
    } else throw new Error("Unknown or incomplete local probe option");
  }
  if (!values.allow) throw new Error("Explicit --allow-synthetic required");
  if (!/^[a-zA-Z0-9_-]{1,64}$/.test(values.username || "")) throw new Error("Explicit existing local username required");
  if (!values.out) throw new Error("Explicit run-specific report path required");
  values.out = resolve(root, values.out);
  const path = relative(resolve(root, "reports"), values.out);
  if (!path || path.startsWith("..") || isAbsolute(path)) throw new Error("Report must stay under reports");
  return values;
}

export async function run(args) {
  const source = await readFile(fileURLToPath(import.meta.url));
  const expected = await consoleSources(resolve(root, "frontend"));
  const report = {
    passed: false, website: base, data_provenance: "synthetic",
    authentication: "Existing Keycloak identity, authorization code with PKCE",
    credentials_logged_or_changed: false, users_created_or_changed: false,
    public_internet_deployment: false, model_effectiveness_measured: false,
    source_sha256: { "frontend/scripts/verify-local-installation.mjs": createHash("sha256").update(source).digest("hex") },
    console_source_sha256: expected,
    scope: "Existing local Compose login, live healthy scoring, immutable late-event evidence and display; not a Kafka partition-order, production or model-effectiveness certification",
  };
  let browser, stage = "configuration";
  try {
    process.loadEnvFile(resolve(root, ".env"));
    const password = process.env.MULENET_DEMO_ADMIN_PASSWORD;
    assert(typeof password === "string" && password.length >= 24);
    const dependencyRoot = resolve(process.env.MULENET_BROWSER_FRONTEND_DIR || resolve(root, "frontend"));
    const { chromium } = createRequire(resolve(dependencyRoot, "package.json"))("playwright");
    browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
    const page = await context.newPage();
    let streamConnected = false, browserErrors = 0;
    page.on("pageerror", () => browserErrors++);
    page.on("response", response => {
      if (new URL(response.url()).pathname === "/api/v1/events" && response.status() === 200) streamConnected = true;
    });
    stage = "running_frontend_manifest";
    const manifestResponse = await context.request.get(`${base}/build-manifest.json`);
    assert.equal(manifestResponse.status(), 200);
    const manifest = await manifestResponse.json();
    assert.equal(manifest.format, "mulenet-console-v1");
    assert.deepEqual(manifest.source_sha256, expected);
    assert((manifestResponse.headers()["content-security-policy"] || "").includes(`connect-src 'self' ${issuerOrigin}`));
    stage = "existing_identity_login";
    await page.goto(base, { waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "Continue with single sign-on", exact: true }).click();
    await page.waitForURL(url => url.origin === issuerOrigin);
    await page.locator("#username").fill(args.username);
    await page.locator("#password").fill(password);
    const sessionPromise = page.waitForResponse(response => new URL(response.url()).pathname === "/api/v1/auth/session");
    await page.locator("#kc-login").click();
    const session = await sessionPromise;
    assert.equal(session.status(), 200);
    const identity = await session.json();
    assert.equal(identity.tenant, "demo");
    assert(identity.roles.includes("ADMIN"));
    const authorization = (await session.request().allHeaders()).authorization;
    assert(authorization?.startsWith("Bearer "));
    const headers = { Authorization: authorization };
    const runId = `upgrade-probe-${randomUUID()}`;
    const time = Math.floor(Date.now() / 1000) - 10;
    const payment = (name, ts) => ({
      transaction_id: `${runId}-${name}`, source: `${runId}-${name}-source`, target: `${runId}-hub`,
      ts, amount: 49000, currency: "INR", kind: "TRANSFER", device_id: `${runId}-device`, ip_address: null,
    });
    const ingest = async value => {
      const response = await context.request.post(`${base}/api/v1/transactions`, { headers, data: { transactions: [value] } });
      assert.equal(response.status(), 202);
      const accepted = await response.json();
      assert.equal(accepted.external_intervention, false);
      assert.equal(accepted.transaction_ids.length, 1);
      return accepted.transaction_ids[0];
    };
    const decisions = async id => {
      for (let attempt = 0; attempt < 60; attempt++) {
        const response = await context.request.get(`${base}/api/v1/decisions`, { headers });
        assert.equal(response.status(), 200);
        const rows = (await response.json()).map(decisionRecord).filter(row => row.result.transaction_id === id);
        if (rows.length === 2) {
          assert(rows.every(row => row.result.data_provenance === "synthetic" && row.result.degraded === false));
          return rows;
        }
        await wait(1000);
      }
      throw new Error("Actual transaction decisions did not arrive");
    };
    stage = "newer_event";
    const newerId = await ingest(payment("newer", time));
    const newer = await decisions(newerId);
    stage = "older_event";
    const olderPayment = payment("older", time - 60);
    const olderId = await ingest(olderPayment);
    const older = await decisions(olderId);
    for (const row of older) {
      assert.equal(row.result.out_of_order, true);
      assert.equal(row.result.event_time_lag_seconds, 60);
      assert.equal(row.result.context_knowledge_basis, "processed_ledger_prefix");
      assert.equal(row.result.context_observation_sequence, newer[0].result.context_observation_sequence + 1);
      assert(row.result.reason_codes.some(reason => reason.code === "OUT_OF_ORDER_OBSERVATION"));
      assert(row.result.evidence.edges.length > 0);
      assert(row.result.evidence.edges.every(edge => edge.ts <= time - 60 && edge.transaction_id !== newerId));
    }
    for (const row of newer) {
      const response = await context.request.get(`${base}/api/v1/decisions/${row.decision_id}`, { headers });
      assert.equal(response.status(), 200);
      assert.deepEqual(decisionRecord(await response.json()).result, row.result);
    }
    stage = "idempotent_resubmission";
    assert.equal(await ingest(olderPayment), olderId);
    const resubmitted = await decisions(olderId);
    assert.deepEqual(resubmitted.map(row => row.decision_id).sort(), older.map(row => row.decision_id).sort());
    const next = await decisions(await ingest(payment("next", time + 5)));
    assert(next.every(row => row.result.context_observation_sequence === older[0].result.context_observation_sequence + 1));
    stage = "authenticated_display_and_boundaries";
    await page.getByRole("button", { name: `Open decision ${older[0].decision_id}`, exact: true }).waitFor({ timeout: 30000 });
    await page.getByRole("button", { name: `Open decision ${older[0].decision_id}`, exact: true }).click();
    await page.locator(".react-flow__node").first().waitFor({ timeout: 30000 });
    assert(streamConnected);
    assert.equal(browserErrors, 0);
    const unauthorized = await context.request.get(`${base}/api/v1/decisions`);
    assert([401, 403].includes(unauthorized.status()));
    const seed = await context.request.post(`${base}/api/demo/seed`, { headers, data: {} });
    assert([403, 404].includes(seed.status()));
    const screenshotDir = resolve(root, ".tools/local-upgrade-browser", runId);
    await mkdir(screenshotDir, { recursive: true });
    for (const [name, viewport] of [["desktop", { width: 1440, height: 1000 }], ["mobile", { width: 390, height: 844 }]]) {
      await page.setViewportSize(viewport);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false);
      await page.screenshot({ path: resolve(screenshotDir, `${name}.png`), fullPage: true });
    }
    stage = "provider_logout";
    await page.getByRole("button", { name: "Sign out", exact: true }).click();
    await page.getByRole("button", { name: "Continue with single sign-on", exact: true }).waitFor({ timeout: 30000 });
    assert.deepEqual(await consoleSources(resolve(root, "frontend")), expected);
    assert.deepEqual(await readFile(fileURLToPath(import.meta.url)), source);
    Object.assign(report, {
      passed: true, decisions_observed: newer.length + older.length + next.length,
      out_of_order_decisions: older.length, degraded_decisions: 0, prior_decisions_unchanged: true,
      future_edges_excluded: true, idempotent_api_resubmission: true,
      authenticated_event_stream: streamConnected, provider_logout: true,
      unauthorized_decisions_status: unauthorized.status(), disabled_demo_seed_status: seed.status(),
      model_versions: [...new Set([...newer, ...older, ...next].map(row => row.result.model_version))],
      screenshots: ["desktop", "mobile"].map(name => relative(root, resolve(screenshotDir, `${name}.png`))),
      browser_errors: browserErrors, source_unchanged_during_run: true,
    });
    await context.close();
  } catch (error) {
    Object.assign(report, { failed_stage: stage, error_type: error.name });
  } finally {
    if (browser) await browser.close();
    await mkdir(dirname(args.out), { recursive: true });
    await writeFile(args.out, JSON.stringify(report, null, 2) + "\n");
  }
  console.log(JSON.stringify({ passed: report.passed, failed_stage: report.failed_stage, scope: report.scope }));
  return report;
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  try {
    const report = await run(options(process.argv.slice(2)));
    if (!report.passed) process.exitCode = 1;
  } catch {
    console.error("Local installation probe refused invalid configuration; no credentials were printed");
    process.exitCode = 1;
  }
}
