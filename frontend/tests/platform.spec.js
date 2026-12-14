import { test, expect } from "@playwright/test";
import { setTimeout as wait } from "node:timers/promises";

const fixture = JSON.parse(process.env.MULENET_BROWSER_FIXTURE || "null");
if (!fixture?.backend || !fixture.passwords || !fixture.decisions)
  throw new Error(
    "Real backend fixture is required; no synthetic API substitute",
  );
test.beforeEach(async ({ browserName }, info) => {
  if (browserName !== "chromium")
    throw new Error(
      "This acceptance profile requires the configured Chromium engine",
    );
  fixture.decision = fixture.decisions[info.project.name];
});
async function login(page, role) {
  if (fixture.authentication === "oidc") {
    await page
      .getByRole("button", {
        name: "Continue with single sign-on",
        exact: true,
      })
      .click();
    await page.waitForURL((url) => url.origin === fixture.issuer_origin);
    await page.locator("#username").fill(role);
    await page.locator("#password").fill(fixture.passwords[role]);
    const session = page.waitForResponse(
      (response) => new URL(response.url()).pathname === "/api/v1/auth/session",
    );
    await page.locator("#kc-login").click();
    const response = await session;
    if (response.status() !== 200) {
      const authorization = response.request().headers()["authorization"] || "";
      const parts = authorization.replace(/^Bearer /, "").split(".");
      const claims =
        parts.length === 3
          ? JSON.parse(Buffer.from(parts[1], "base64url").toString("utf8"))
          : {};
      const header =
        parts.length === 3
          ? JSON.parse(Buffer.from(parts[0], "base64url").toString("utf8"))
          : {};
      const direct = await fetch(`${fixture.backend}/api/v1/auth/session`, {
        headers: { Authorization: authorization },
      });
      console.log(
        JSON.stringify({
          oidc_diagnostic: {
            issuer_matches:
              claims.iss === `${fixture.issuer_origin}/realms/mulenet`,
            audience_matches: [claims.aud].flat().includes("mulenet-api"),
            tenant_matches: claims.tenant === "oidc-test",
            role_present: claims.realm_access?.roles?.includes(role) === true,
            bearer_present: parts.length === 3,
            algorithm: header.alg,
            token_type: header.typ,
            unexpired: claims.exp * 1000 > Date.now(),
            subject_valid:
              typeof claims.sub === "string" &&
              claims.sub.length > 0 &&
              claims.sub.length <= 256,
            direct_status: direct.status,
            rejection: direct.headers.get("www-authenticate")?.slice(0, 512),
          },
        }),
      );
    }
    expect(response.status()).toBe(200);
    await expect(
      page.getByRole("button", { name: "Sign out", exact: true }),
    ).toBeVisible();
    return;
  }
  async function submit() {
    await page.getByLabel("Username", { exact: true }).fill(role);
    await page
      .getByLabel("Password", { exact: true })
      .fill(fixture.passwords[role]);
    const result = page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/auth/login" &&
        response.request().method() === "POST",
    );
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    return result;
  }
  let response = await submit();
  if (response.status() === 429) {
    const seconds = Number(response.headers()["retry-after"]);
    expect(Number.isInteger(seconds) && seconds > 0 && seconds <= 60).toBe(
      true,
    );
    await expect(page.getByRole("alert")).toContainText(
      "Request limit reached",
    );
    test.info().annotations.push({
      type: "server-throttle",
      description: `Respected Retry-After: ${seconds}s; one explicit resubmission`,
    });
    // Respect the real server cooldown instead of weakening or bypassing the throttle.
    await wait(seconds * 1000 + 100);
    response = await submit();
  }
  expect(response.status()).toBe(200);
  await expect(
    page.getByRole("button", { name: "Sign out", exact: true }),
  ).toBeVisible();
}
async function signOut(page) {
  const callback =
    fixture.authentication === "oidc"
      ? page.waitForResponse(
          (response) =>
            new URL(response.url()).pathname === "/auth/logout-callback" &&
            response.request().isNavigationRequest(),
        )
      : null;
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  if (callback) await callback;
  await expect(
    page.getByRole("heading", { name: "Sign in", exact: true }),
  ).toBeVisible();
}
async function navigate(page, name) {
  const nav = page.getByRole("navigation", { name: "Investigator navigation" });
  if (!(await nav.isVisible()))
    await page
      .getByRole("button", { name: "Open navigation", exact: true })
      .click();
  await nav.getByRole("link", { name, exact: true }).click();
}
async function openCase(page) {
  await navigate(page, "Decisions");
  await page
    .getByRole("button", {
      name: `Open decision ${fixture.decision}`,
      exact: true,
    })
    .click();
  await expect(
    page.getByRole("heading", { name: "Observed evidence", exact: true }),
  ).toBeVisible();
}

test("real login, tenant queue, evidence, notes, privileged release and policy audit", async ({
  page,
}, info) => {
  const errors = [],
    leakedUrls = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => {
    if (/[?&](token|access_token)=/.test(request.url()))
      leakedUrls.push(request.url());
  });
  await page.goto("/");
  await login(page, "analyst");
  await expect(page.locator(".research-notice")).toContainText(
    fixture.authentication === "oidc" ? "RESEARCH ONLY" : "SIMULATED",
  );
  await expect
    .poll(() => page.locator(".nav-foot").textContent())
    .toContain("Connected");
  await expect(
    page.getByRole("link", { name: "Review policy", exact: true }),
  ).toHaveCount(0);
  await openCase(page);
  await expect(page.locator(".degraded-banner")).toContainText(
    "No substitute model probability",
  );
  await expect(page.locator(".react-flow__node")).not.toHaveCount(0);
  await expect(page.getByLabel("Action", { exact: true })).toBeVisible();
  await expect(
    page
      .getByLabel("Action", { exact: true })
      .getByRole("option", { name: "RELEASE", exact: true }),
  ).toHaveCount(0);
  await page
    .getByLabel("Rationale", { exact: true })
    .fill("Browser analyst reviewed the observed synthetic evidence.");
  await page
    .getByRole("button", { name: "Record review", exact: true })
    .click();
  await expect(page.locator(".case-history")).toContainText(
    "Browser analyst reviewed",
  );
  await page.screenshot({
    path: info.outputPath("case-analyst.png"),
    fullPage: true,
  });
  await signOut(page);
  await login(page, "supervisor");
  await openCase(page);
  await page.getByLabel("Action", { exact: true }).selectOption("RELEASE");
  await page
    .getByLabel("Rationale", { exact: true })
    .fill(
      "Browser supervisor released this simulated review after examining evidence.",
    );
  await page
    .getByRole("button", { name: "Record review", exact: true })
    .click();
  await expect(page.locator(".case-summary .status")).toHaveText("RELEASED");
  await navigate(page, "Audit trail");
  await expect(page.locator("table")).toContainText("CASE_RELEASE");
  await navigate(page, "Health & drift");
  await expect(page.locator(".drift-state [role=alert]")).toBeVisible();
  await expect(page.locator(".health-state")).toContainText("false");
  await signOut(page);
  await login(page, "admin");
  await navigate(page, "Review policy");
  const previous = Number(
    (await page.locator(".policy-form .meta").textContent()).match(
      /Current version (\d+)/,
    )[1],
  );
  await page
    .getByLabel("Change rationale", { exact: true })
    .fill(
      "Browser admin recorded a reviewed policy version for this synthetic fixture.",
    );
  await page
    .getByRole("button", { name: "Save policy version", exact: true })
    .click();
  await expect(page.locator(".policy-form .meta")).toContainText(
    `Current version ${previous + 1}.`,
  );
  await page.screenshot({
    path: info.outputPath("policy.png"),
    fullPage: true,
  });
  const geometry = await page.evaluate(() => ({
    width: innerWidth,
    document: document.documentElement.scrollWidth,
    persisted: localStorage.length,
    session: Object.keys(sessionStorage).filter((key) =>
      /user|token/i.test(key),
    ),
  }));
  expect(geometry.document).toBeLessThanOrEqual(geometry.width + 1);
  expect(geometry.persisted).toBe(0);
  expect(geometry.session).toEqual([]);
  expect(leakedUrls).toEqual([]);
  expect(errors).toEqual([]);
});

test("auditor is read-only and refresh does not restore a browser-stored credential", async ({
  page,
}) => {
  await page.goto("/");
  await login(page, "auditor");
  await openCase(page);
  await expect(
    page.getByRole("button", { name: "Record review", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByText("Read-only auditor session.", { exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Sign in", exact: true }),
  ).toBeVisible();
});

if (fixture.authentication === "oidc") {
  test("untrusted OIDC callback state cannot create a session", async ({
    page,
  }) => {
    await page.goto("/auth/callback?code=not-issued&state=not-saved");
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Sign out", exact: true }),
    ).toHaveCount(0);
    expect(new URL(page.url()).search).toBe("");
    const response = await page.request.get("/api/v1/decisions");
    expect(response.status()).toBe(401);
  });
}
