import { preview } from "vite";
import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFile, writeFile, readdir, mkdir, unlink } from "node:fs/promises";
import { resolve } from "node:path";
import { consoleSources } from "./build-console-manifest.mjs";

let input = "";
for await (const chunk of process.stdin) {
  input += chunk;
  if (input.length > 32768) throw new Error("Oversized test fixture");
}
const fixture = JSON.parse(input);
if (!["demo", "oidc"].includes(fixture.authentication))
  throw new Error("An explicit demo or OIDC acceptance profile is required");
const oidc = fixture.authentication === "oidc";
const browserConfig = oidc
  ? "playwright.oidc.config.js"
  : "playwright.platform.config.js";
const browserReport = `../reports/${oidc ? "frontend-oidc-browser-tests" : "frontend-browser-tests"}.json`;
const acceptanceReport = `../reports/${oidc ? "frontend-oidc" : "frontend-platform"}.json`;
const backend = new URL(fixture.backend);
const octets = backend.hostname.split(".").map(Number);
const privateBridge =
  fixture.local_wsl_bridge === true &&
  octets.length === 4 &&
  octets.every(
    (value) => Number.isInteger(value) && value >= 0 && value < 256,
  ) &&
  (octets[0] === 10 ||
    (octets[0] === 172 && octets[1] >= 16 && octets[1] <= 31) ||
    (octets[0] === 192 && octets[1] === 168));
if (
  backend.protocol !== "http:" ||
  (!["127.0.0.1", "localhost"].includes(backend.hostname) && !privateBridge) ||
  backend.username ||
  backend.password ||
  backend.search ||
  backend.hash ||
  backend.pathname !== "/"
)
  throw new Error(
    "Only loopback or an explicitly selected local WSL test bridge is permitted",
  );
const secrets = Object.values(fixture.passwords);
await writeFile(
  acceptanceReport,
  JSON.stringify({
    pass: false,
    state: "running_or_incomplete",
    data_provenance: "synthetic",
  }) + "\n",
);
await unlink(browserReport).catch((error) => {
  if (error.code !== "ENOENT") throw error;
});
const redact = (text) =>
  secrets
    .reduce(
      (value, secret) => value.replaceAll(secret, "[REDACTED TEST CREDENTIAL]"),
      text,
    )
    .replace(
      /\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b/g,
      "[REDACTED JWT]",
    );
const sources = [];
async function walk(directory) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const path = `${directory}/${entry.name}`;
    if (entry.isDirectory()) await walk(path);
    else sources.push(path);
  }
}
await walk("src/platform");
sources.push(
  "src/main.jsx",
  "index.html",
  "package.json",
  "package-lock.json",
  "vite.config.js",
  "playwright.platform.config.js",
  "tests/platform.spec.js",
  "scripts/run-platform-browser.mjs",
  "scripts/build-console-manifest.mjs",
  "playwright.oidc.config.js",
  "Dockerfile",
  "nginx.conf",
  "nginx-main.conf",
  "start-nginx.sh",
);
async function hashes(directory = ".") {
  return Object.fromEntries(
    await Promise.all(
      sources.sort().map(async (path) => [
        path,
        createHash("sha256")
          .update(await readFile(resolve(directory, path)))
          .digest("hex"),
      ]),
    ),
  );
}
const before = await hashes();
const checkout = process.env.MULENET_BROWSER_SOURCE_DIR || ".";
if (JSON.stringify(before) !== JSON.stringify(await hashes(checkout)))
  throw new Error(
    "Browser fixture source differs from the checkout; prepare it again",
  );
let server, uiUrl;
if (oidc) {
  const ui = new URL(fixture.frontend);
  if (
    ui.protocol !== "http:" ||
    !["127.0.0.1", "localhost"].includes(ui.hostname) ||
    ui.username ||
    ui.password ||
    ui.pathname !== "/" ||
    ui.search ||
    ui.hash
  )
    throw new Error(
      "The real frontend fixture must be an explicit loopback origin",
    );
  uiUrl = ui.origin;
  const response = await fetch(`${uiUrl}/build-manifest.json`, {
    cache: "no-store",
    signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) throw new Error("Built frontend manifest is unavailable");
  const manifest = await response.json();
  if (
    manifest.format !== "mulenet-console-v1" ||
    JSON.stringify(manifest.source_sha256) !==
      JSON.stringify(await consoleSources(checkout))
  )
    throw new Error("The running Nginx image does not match the checkout");
  const csp = response.headers.get("content-security-policy") || "";
  if (!csp.includes(`connect-src 'self' ${fixture.issuer_origin}`))
    throw new Error(
      "The actual frontend CSP does not allow the selected identity provider",
    );
} else {
  const build = spawnSync(
    process.execPath,
    ["node_modules/vite/bin/vite.js", "build"],
    { encoding: "utf8", timeout: 120000 },
  );
  if (build.status !== 0)
    throw new Error(
      `Console build failed: ${redact((build.stderr || "") + (build.stdout || ""))}`,
    );
  server = await preview({
    configFile: resolve("vite.config.js"),
    preview: {
      host: "127.0.0.1",
      port: 5181,
      strictPort: true,
      proxy: { "/api": { target: backend.origin, changeOrigin: true } },
    },
  });
  uiUrl = "http://127.0.0.1:5181";
}
let outcome;
try {
  outcome = await new Promise((resolve, reject) => {
    const child = spawn(
      process.execPath,
      [
        "node_modules/@playwright/test/cli.js",
        "test",
        "--config",
        browserConfig,
      ],
      {
        env: {
          ...process.env,
          PLATFORM_UI_URL: uiUrl,
          PLATFORM_BROWSER_CHANNEL:
            process.platform === "win32" ? "msedge" : "",
          MULENET_BROWSER_FIXTURE: JSON.stringify(fixture),
        },
      },
    );
    let stdout = "",
      stderr = "";
    const deadline = setTimeout(() => child.kill(), 300000);
    child.stdout.on("data", (chunk) => {
      stdout += chunk;
      if (stdout.length > 16000000) child.kill();
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk;
      if (stderr.length > 16000000) child.kill();
    });
    child.on("error", (error) => {
      clearTimeout(deadline);
      reject(error);
    });
    child.on("close", (status) => {
      clearTimeout(deadline);
      resolve({ status, stdout, stderr });
    });
  });
} finally {
  if (server) await new Promise((resolve) => server.httpServer.close(resolve));
}
await mkdir("../.tools", { recursive: true });
await writeFile(
  `../.tools/${oidc ? "oidc-browser" : "platform-browser"}.log`,
  redact((outcome.stdout || "") + (outcome.stderr || "")),
);
const raw = redact(await readFile(browserReport, "utf8"));
await writeFile(browserReport, raw);
const result = JSON.parse(raw),
  after = await hashes();
const browserTests = result.suites.flatMap((suite) =>
  (suite.specs || []).flatMap((spec) =>
    (spec.tests || []).map((test) => ({
      title: spec.title,
      project: test.projectName,
      results: test.results.map((entry) => entry.status),
      annotations: test.annotations,
    })),
  ),
);
const requiredFlows = [
  "real login, tenant queue, evidence, notes, privileged release and policy audit",
  "auditor is read-only and refresh does not restore a browser-stored credential",
];
if (oidc)
  requiredFlows.push("untrusted OIDC callback state cannot create a session");
const requiredFlowsPassed = ["desktop", "mobile"].every((project) =>
  requiredFlows.every((title) =>
    browserTests.some(
      (test) =>
        test.project === project &&
        test.title === title &&
        test.results.length === 1 &&
        test.results[0] === "passed",
    ),
  ),
);
const receipt = {
  data_provenance: "synthetic",
  scope:
    "Real Spring HTTP + Kafka/Postgres/Redis/ML test stack; controlled ML outage creates the reviewed holds; no API mocking",
  authentication: fixture.authentication,
  frontend_surface: oidc
    ? "manifest-verified Nginx image"
    : "Vite production preview",
  browser: result.stats,
  source_sha256: before,
  source_unchanged: JSON.stringify(before) === JSON.stringify(after),
  checkout_unchanged:
    JSON.stringify(before) === JSON.stringify(await hashes(checkout)),
  exit_code: outcome.status,
  required_flows_passed: requiredFlowsPassed,
};
receipt.pass =
  outcome.status === 0 &&
  receipt.source_unchanged &&
  receipt.checkout_unchanged &&
  requiredFlowsPassed &&
  result.stats.expected === (oidc ? 6 : 4) &&
  result.stats.unexpected === 0 &&
  result.stats.skipped === 0 &&
  result.stats.flaky === 0;
await writeFile(acceptanceReport, JSON.stringify(receipt, null, 2) + "\n");
console.log(
  JSON.stringify({
    pass: receipt.pass,
    browser: result.stats,
    source_unchanged: receipt.source_unchanged,
  }),
);
if (!receipt.pass) process.exitCode = 1;
