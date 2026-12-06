import { expect, test } from "@playwright/test";

const user = {
  id: "00000000-0000-0000-0000-000000000001",
  email: "aline.uwimana@umurage.test",
  full_name: "Aline Uwimana",
  role: "ASSIGNED_STAFF",
  department_id: null,
  is_active: true,
  is_sample: true,
};

async function mockSession(page: import("@playwright/test").Page, state: { revoked: boolean; logoutFails?: boolean }) {
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname === "/api/auth/me") {
      return route.fulfill({ status: state.revoked ? 401 : 200, json: state.revoked ? { detail: "Session revoked" } : user });
    }
    if (url.pathname === "/api/auth/refresh") return state.revoked
      ? route.fulfill({ status: 401, json: { detail: "Session revoked" } })
      : route.fulfill({ json: { access_token: "sample-access-token", expires_in: 900 } });
    if (url.pathname === "/api/auth/logout") {
      if (state.logoutFails) return route.fulfill({ status: 503, json: { detail: "Logout unavailable" } });
      state.revoked = true;
      return route.fulfill({ status: 204, body: "" });
    }
    if (url.pathname.startsWith("/api/cases")) return route.fulfill({ json: [] });
    return route.fulfill({ status: 404, json: { detail: "Not found" } });
  });
}

test("protected workspace pages are not cached", async ({ request }) => {
  const response = await request.get("/dashboard");

  expect(response.headers()["cache-control"]).toContain("no-store");
  expect(response.headers().pragma).toBe("no-cache");
  expect(response.headers().expires).toBe("0");
});

test("a new tab with no access token establishes its session through the refresh cookie", async ({ page }) => {
  let meCalls = 0;
  let refreshCalls = 0;
  await page.route("**/api/auth/me", async (route) => {
    meCalls += 1;
    if (!route.request().headers().authorization) return route.fulfill({ status: 401, json: { detail: "Invalid or expired access token" } });
    return route.fulfill({ json: user });
  });
  await page.route("**/api/auth/refresh", async (route) => {
    refreshCalls += 1;
    return route.fulfill({ json: { access_token: "fresh-access-token", expires_in: 900 } });
  });
  await page.route("**/api/cases", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/cases/**", (route) => route.fulfill({ json: [] }));
  await page.goto("/cases");
  await expect(page.locator(".cases-title")).toBeVisible();
  expect(meCalls).toBe(1);
  expect(refreshCalls).toBe(1);
});

test("refreshes an expired access token before checking the current user", async ({ page }) => {
  const expiredToken = `e30.${Buffer.from(JSON.stringify({ exp: 1 })).toString("base64url")}.signature`;
  const freshToken = `e30.${Buffer.from(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 900 })).toString("base64url")}.signature`;
  let refreshCalls = 0;
  let meCalls = 0;
  let unauthorizedMeResponses = 0;

  await page.route("**/api/**", (route) => route.fulfill({ json: {} }));
  await page.route("**/api/auth/login", (route) => route.fulfill({
    json: { access_token: expiredToken, token_type: "bearer", expires_in: 900 },
  }));
  await page.route("**/api/auth/refresh", (route) => {
    refreshCalls += 1;
    return route.fulfill({ json: { access_token: freshToken, token_type: "bearer", expires_in: 900 } });
  });
  await page.route("**/api/auth/me", (route) => {
    meCalls += 1;
    if (route.request().headers().authorization !== `Bearer ${freshToken}`) {
      return route.fulfill({ status: 401, json: { detail: "Invalid or expired access token" } });
    }
    return route.fulfill({ json: user });
  });
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({ json: {
    role: user.role,
    as_of: "2026-12-04T10:00:00Z",
    metrics: { accessible_cases: 0, registered_by_me: 0, drafts_by_me: 0, assigned_to_me: 0, supervised_by_me: 0, total_users: 1 },
    status_counts: {},
    workflow_counts: {},
    recent_cases: [],
  } }));
  page.on("response", (response) => {
    if (new URL(response.url()).pathname === "/api/auth/me" && response.status() === 401) unauthorizedMeResponses += 1;
  });

  await page.goto("/login");
  await page.getByLabel("Email").fill(user.email);
  await page.getByLabel("Password", { exact: true }).fill("sample-test-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole("heading", { name: "Overview", exact: true })).toBeVisible();
  expect(refreshCalls).toBe(1);
  expect(meCalls).toBe(1);
  expect(unauthorizedMeResponses).toBe(0);
});

test("simultaneous expired API requests share one refresh and retry", async ({ page }) => {
  let refreshCalls = 0;
  const firstAttempt = new Set<string>();
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: user }));
  await page.route("**/api/auth/refresh", async (route) => {
    refreshCalls += 1;
    await new Promise((resolve) => setTimeout(resolve, 100));
    return route.fulfill({ json: { access_token: "fresh-access-token", expires_in: 900 } });
  });
  await page.route("**/api/cases/assignees", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/cases/catalogues", (route) => {
    const key = route.request().url();
    if (!firstAttempt.has(key)) { firstAttempt.add(key); return route.fulfill({ status: 401, json: { detail: "Invalid or expired access token" } }); }
    return route.fulfill({ json: { legal_work_categories: [], request_types: [], tax_regimes: [], tax_types: [], tax_topics: [], departments: [], organizational_units: [], catalogue_notice: "" } });
  });
  await page.route("**/api/cases", (route) => {
    const key = route.request().url();
    if (!firstAttempt.has(key)) { firstAttempt.add(key); return route.fulfill({ status: 401, json: { detail: "Invalid or expired access token" } }); }
    return route.fulfill({ json: [] });
  });
  await page.goto("/cases/new");
  await expect(page.getByRole("heading", { name: "Register a new case" })).toBeVisible();
  await expect(page.getByRole("button", { name: /External submitter/ })).toBeVisible();
  expect(refreshCalls).toBe(2); // One bootstrap refresh, one shared refresh for both 401s.
});

test("temporary refresh failure does not log out", async ({ page }) => {
  await page.route("**/api/auth/refresh", (route) => route.fulfill({ status: 503, json: { detail: "Temporarily unavailable" } }));
  await page.goto("/cases");
  await expect(page.getByRole("heading", { name: "Workspace connection paused" })).toBeVisible();
  await expect(page).not.toHaveURL(/\/login/);
  expect(await page.evaluate(() => sessionStorage.getItem("umurage_access_token"))).toBeNull();
});

test("403 permission errors do not expire the session", async ({ page }) => {
  await page.route("**/api/auth/refresh", (route) => route.fulfill({ json: { access_token: "sample-access-token", expires_in: 900 } }));
  await page.route("**/api/auth/me", (route) => route.fulfill({ status: 403, json: { detail: "Insufficient role permissions" } }));
  await page.goto("/cases");
  await expect(page.getByRole("heading", { name: "Workspace connection paused" })).toBeVisible();
  await expect(page).not.toHaveURL(/\/login/);
  expect(await page.evaluate(() => sessionStorage.getItem("umurage_access_token"))).toBeNull();
});

test("protected page content remains hidden while session validation is pending", async ({ page }) => {
  let release!: () => void;
  const waiting = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/api/auth/refresh", async (route) => {
    await waiting;
    return route.fulfill({ json: { access_token: "sample-access-token", expires_in: 900 } });
  });
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: user }));
  await page.route("**/api/cases", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/cases/**", (route) => route.fulfill({ json: [] }));
  await page.goto("/cases");
  await expect(page.getByLabel("Loading secure workspace")).toBeVisible();
  await expect(page.locator(".cases-title")).toHaveCount(0);
  release();
  await expect(page.locator(".cases-title")).toBeVisible();
});

test("logout replaces the current history entry and browser Back cannot restore the workspace", async ({ page }) => {
  const state = { revoked: false };
  await mockSession(page, state);
  await page.goto("/cases");
  await expect(page.locator(".cases-title")).toBeVisible();
  await page.getByRole("button", { name: /Account menu for/ }).click();
  await page.getByRole("menuitem", { name: /Log out/ }).click();
  await expect(page).toHaveURL(/\/login\?reason=logged-out/);
  await page.goBack();
  await expect(page).not.toHaveURL(/\/cases/);
  await expect(page.getByRole("heading", { name: "Case management" })).toHaveCount(0);
});

test("direct URL and refresh after logout require authentication", async ({ page }) => {
  const state = { revoked: true };
  await mockSession(page, state);
  await page.goto("/cases/new");
  await expect(page).toHaveURL(/\/login/);
  await page.goto("/cases/new");
  await page.reload();
  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByText("Your session has expired. Please sign in again.")).toBeVisible();
});

test("a logout in one tab clears the other tab's authenticated workspace", async ({ context }) => {
  const state = { revoked: false };
  const first = await context.newPage();
  const second = await context.newPage();
  await mockSession(first, state);
  await mockSession(second, state);
  await first.goto("/cases");
  await second.goto("/cases");
  await expect(second.locator(".cases-title")).toBeVisible();
  await first.getByRole("button", { name: /Account menu for/ }).click();
  await first.getByRole("menuitem", { name: /Log out/ }).click();
  await expect(first).toHaveURL(/\/login/);
  await expect(second).toHaveURL(/\/login/);
  await expect(second.getByRole("heading", { name: "Case management" })).toHaveCount(0);
});

test("a failed logout does not claim success or clear the active session", async ({ page }) => {
  const state = { revoked: false, logoutFails: true };
  await mockSession(page, state);
  await page.goto("/cases");
  await expect(page.locator(".cases-title")).toBeVisible();
  await page.getByRole("button", { name: /Account menu for/ }).click();
  await page.getByRole("menuitem", { name: /Log out/ }).click();
  await expect(page.getByText("We couldn’t end your session. Check your connection and try again.", { exact: true })).toBeVisible();
  await expect(page).toHaveURL(/\/cases$/);
  await expect(page.locator(".cases-title")).toBeVisible();
});
