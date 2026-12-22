import assert from "node:assert/strict";
import test from "node:test";
import { validateFixture, waitForDemoApi } from "../scripts/probe-demo.mjs";

test("demo probe requires explicit simulation and rejects credential exfiltration origins", () => {
  const value = { origin: "http://localhost:3017", allow_synthetic: true, browser: false, report_id: "demo-unit-proof", passwords: { admin: "fixture-" + "a".repeat(48), analyst: "fixture-" + "b".repeat(48) } };
  assert.equal(validateFixture(value), "http://localhost:3017");
  for (const change of [
    { allow_synthetic: false }, { origin: "https://outside.example" },
    { origin: "http://username:password@localhost:3017" }, { origin: "http://localhost:3017/path" },
    { origin: "http://localhost:3017/?token=bad" }, { report_id: "../escape" },
    { browser: "yes" }, { passwords: { admin: value.passwords.admin, analyst: value.passwords.admin } },
  ]) assert.throws(() => validateFixture({ ...value, ...change }));
});

test("demo readiness is bounded and never authenticates against an unready or unexpected service", async () => {
  let calls = 0;
  const ready = () => Response.json({ mode: "demo", simulated: true, production_approved: false });
  assert.equal(await waitForDemoApi(async (path, options) => {
    assert.equal(path, "/api/v1/auth/config"); assert.equal(options.headers, undefined);
    return ++calls === 1 ? new Response(null, { status: 503 }) : ready();
  }, { attempts: 2, delay: 0 }), 2);
  calls = 0;
  await assert.rejects(waitForDemoApi(async () => { calls++; return new Response(null, { status: 403 }); }, { attempts: 2, delay: 0 }));
  assert.equal(calls, 1);
  calls = 0;
  await assert.rejects(waitForDemoApi(async () => { calls++; throw new TypeError("unreachable"); }, { attempts: 2, delay: 0 }));
  assert.equal(calls, 2);
  await assert.rejects(waitForDemoApi(async () => Response.json({ mode: "oidc", simulated: false }), { attempts: 2, delay: 0 }));
  await assert.rejects(waitForDemoApi(ready, { attempts: 0, delay: 0 }));
});
