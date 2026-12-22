import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdir, readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import { createApi, decisionRecord } from "../src/platform/client.mjs";
import { consoleSources } from "./build-console-manifest.mjs";

const root = fileURLToPath(new URL("../../", import.meta.url));

export function validateFixture(value) {
  const url = new URL(value.origin);
  if (url.protocol !== "http:" || !["localhost", "127.0.0.1"].includes(url.hostname) || url.username || url.password || url.pathname !== "/" || url.search || url.hash)
    throw new Error("Demo requires a credential-free loopback origin");
  if (value.allow_synthetic !== true || typeof value.browser !== "boolean" || !/^demo-[a-z0-9][a-z0-9-]{0,39}$/.test(value.report_id))
    throw new Error("Explicit bounded synthetic demo fixture required");
  if (!value.passwords || !["admin", "analyst"].every(role => typeof value.passwords[role] === "string" && value.passwords[role].length >= 24) || value.passwords.admin === value.passwords.analyst)
    throw new Error("Distinct generated credentials required");
  return url.origin;
}

async function bounded(promise, milliseconds) {
  let timer;
  try {
    return await Promise.race([promise, new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("Live demo deadline exceeded")), milliseconds); })]);
  } finally { clearTimeout(timer); }
}

export async function waitForDemoApi(fetcher, { attempts = 30, delay = 500 } = {}) {
  if (!Number.isInteger(attempts) || attempts < 1 || attempts > 60 || !Number.isInteger(delay) || delay < 0 || delay > 1000)
    throw new Error("Bounded readiness configuration required");
  for (let attempt = 0; attempt < attempts; attempt++) {
    let response;
    try {
      response = await fetcher("/api/v1/auth/config", { signal: AbortSignal.timeout(1000) });
    } catch (error) {
      if (!["TypeError", "TimeoutError"].includes(error.name)) throw error;
    }
    if (response && ![502, 503].includes(response.status)) {
      if (response.status !== 200) throw Object.assign(new Error("Unexpected API readiness status"), { status: response.status });
      const config = await response.json();
      assert.equal(config.mode, "demo"); assert.equal(config.simulated, true); assert.equal(config.production_approved, false);
      return attempt + 1;
    }
    if (response?.body) await response.body.cancel();
    if (attempt + 1 < attempts) await wait(delay);
  }
  throw new Error("Demo API did not become ready within its declared bound");
}

export async function probe(fixture) {
  const origin = validateFixture(fixture);
  const source = await readFile(fileURLToPath(import.meta.url));
  const expected = await consoleSources(resolve(root, "frontend"));
  const report = {
    passed: false, website: origin, data_provenance: "synthetic", browser_verified: false,
    source_sha256: {
      ...Object.fromEntries(Object.entries(expected).map(([name, digest]) => [`frontend/${name}`, digest])),
      "frontend/scripts/probe-demo.mjs": createHash("sha256").update(source).digest("hex"),
    },
    scope: "Actual local demo login, admin-only seed, Kafka/ML decisions and scoped SSE; no accuracy, OIDC or production claim",
  };
  const fetcher = (path, options = {}) => {
    const headers = new Headers(options.headers);
    headers.set("Origin", origin);
    return fetch(`${origin}${path}`, { ...options, headers, redirect: "error" });
  };
  const api = createApi(fetcher);
  const stop = new AbortController();
  const events = new Map();
  let stream, browser, stage = "manifest";
  try {
    const response = await fetcher("/build-manifest.json");
    assert.equal(response.status, 200);
    assert.deepEqual((await response.json()).source_sha256, expected);
    stage = "api_readiness";
    report.api_readiness_attempts = await waitForDemoApi(fetcher);
    stage = "authentication";
    const login = await api.request("/auth/login", { method: "POST", body: { username: "admin", password: fixture.passwords.admin } });
    assert.equal(login.simulated, true);
    api.setCredential(login.access_token);
    const identity = await api.request("/auth/session");
    assert.equal(identity.demo_mode, true); assert.equal(identity.tenant, "demo"); assert(identity.roles.includes("ADMIN"));
    stage = "stream";
    let connected, rejected;
    const ready = new Promise((resolve, reject) => { connected = resolve; rejected = reject; });
    stream = api.stream(stop.signal, state => {
      if (state === "Connected") connected();
      if (["Disconnected", "Authorization rejected"].includes(state)) rejected(new Error("Stream rejected"));
    }, (type, payload) => { if (type === "decision") events.set(payload.decision_id, payload); });
    await bounded(ready, 20000);
    stage = "admin_seed";
    const seeded = await fetcher("/api/demo/seed", { method: "POST", headers: { Authorization: `Bearer ${login.access_token}` } });
    assert.equal(seeded.status, 200);
    const accepted = await seeded.json();
    assert.equal(accepted.simulated, true);
    assert(accepted.transaction_ids.length > 0);
    const ids = new Set(accepted.transaction_ids);
    assert.equal(ids.size, accepted.transaction_ids.length);
    stage = "healthy_decisions";
    await bounded((async () => { while (!stop.signal.aborted && [...events.values()].filter(row => ids.has(row.transaction_id)).length !== ids.size * 2) await wait(100); })(), 60000);
    const decisions = [...events.values()].filter(row => ids.has(row.transaction_id));
    assert(decisions.every(row => row.degraded === false && row.data_provenance === "synthetic" && row.external_intervention === false));
    const persisted = await api.request("/decisions");
    assert(decisions.every(row => persisted.some(saved => saved.decision_id === row.decision_id)));
    stage = "negative_boundaries";
    const unauthorized = await fetcher("/api/v1/decisions");
    assert([401, 403].includes(unauthorized.status));
    const analyst = createApi(fetcher);
    const analystLogin = await analyst.request("/auth/login", { method: "POST", body: { username: "analyst", password: fixture.passwords.analyst } });
    const denied = await fetcher("/api/demo/seed", { method: "POST", headers: { Authorization: `Bearer ${analystLogin.access_token}` } });
    assert.equal(denied.status, 403);
    const cors = await fetch(`${origin}/api/v1/auth/config`, { headers: { Origin: "https://untrusted.example" }, redirect: "error" });
    assert.equal(cors.status, 403);
    Object.assign(report, {
      transactions_submitted: ids.size, decisions_observed: decisions.length,
      degraded_decisions: decisions.filter(row => row.degraded).length,
      authenticated_stream: true, unauthorized_decisions_status: unauthorized.status,
      analyst_seed_status: denied.status, untrusted_origin_status: cors.status,
      model_versions: [...new Set(decisions.map(row => row.model_version))],
    });
    if (fixture.browser) {
      stage = "browser";
      const { chromium } = await import("@playwright/test");
      browser = await chromium.launch({ headless: true });
      const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
      const page = await context.newPage();
      let errors = 0;
      page.on("pageerror", () => errors++);
      await page.goto(origin);
      await page.getByLabel("Username", { exact: true }).fill("admin");
      await page.getByLabel("Password", { exact: true }).fill(fixture.passwords.admin);
      await page.getByRole("button", { name: "Sign in", exact: true }).click();
      await page.getByText("SIMULATED DEMO", { exact: true }).waitFor();
      const row = decisionRecord(persisted.find(row => row.decision_id === decisions[0].decision_id));
      await page.getByRole("button", { name: `Open decision ${row.decision_id}`, exact: true }).click();
      await page.locator(".react-flow__node").first().waitFor();
      const screenshots = resolve(root, ".tools/demo", fixture.report_id.slice(5), "browser");
      await mkdir(screenshots, { recursive: true });
      for (const [name, viewport] of [["desktop", { width: 1440, height: 1000 }], ["mobile", { width: 390, height: 844 }]]) {
        await page.setViewportSize(viewport);
        await page.locator(".react-flow__controls-fitview").click();
        await page.waitForFunction(() => {
          const bounds = document.querySelector(".evidence-canvas").getBoundingClientRect();
          return [...document.querySelectorAll(".react-flow__node")].every(node => {
            const box = node.getBoundingClientRect();
            return box.left >= bounds.left && box.right <= bounds.right && box.top >= bounds.top && box.bottom <= bounds.bottom;
          });
        });
        await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo({ top: 0, behavior: "instant" }); });
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false);
        await page.screenshot({ path: resolve(screenshots, `${name}.png`), fullPage: true });
      }
      assert.equal(errors, 0);
      await page.getByRole("button", { name: "Sign out", exact: true }).click();
      await page.getByRole("heading", { name: "Sign in", exact: true }).waitFor();
      report.browser_verified = true;
      report.browser_errors = errors;
      await context.close();
    }
    assert.deepEqual(await consoleSources(resolve(root, "frontend")), expected);
    assert.deepEqual(await readFile(fileURLToPath(import.meta.url)), source);
    report.passed = true;
  } catch (error) {
    Object.assign(report, { failed_stage: stage, error_type: error.name });
    if (Number.isInteger(error.status)) report.response_status = error.status;
  } finally {
    stop.abort();
    if (stream) await stream;
    if (browser) await browser.close();
  }
  return report;
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  try {
    let input = "";
    for await (const chunk of process.stdin) { input += chunk; if (input.length > 32768) throw new Error("Oversized fixture"); }
    const report = await probe(JSON.parse(input));
    console.log(JSON.stringify(report));
    if (!report.passed) process.exitCode = 1;
  } catch {
    console.log(JSON.stringify({ passed: false, reason: "Invalid demo fixture; no credentials printed" }));
    process.exitCode = 1;
  }
}
