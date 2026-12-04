import { expect, test } from "@playwright/test";
import { emptyCase } from "../features/cases/case-api";
import { mockAuthenticatedSession } from "./auth-fixtures";

const user = { id: "recovery-user-1", email: "aline.uwimana@umurage.test", full_name: "Aline Uwimana", role: "ASSIGNED_STAFF", department_id: null, is_active: true, is_sample: true };
const catalogue = { legal_work_categories: [], request_types: [], tax_regimes: [], tax_types: [], tax_topics: [], departments: [], organizational_units: [], catalogue_notice: "Sample catalogue" };

test("session expiry does not show the removed draft-recovery banner after sign-in", async ({ page }) => {
  let createdBody: Record<string, unknown> = {};
  let sessionExpiredOnce = false;
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: user }));
  await page.route("**/api/auth/login", (route) => route.fulfill({ json: { access_token: "signed-in-token", token_type: "bearer", expires_in: 900 } }));
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({ json: {
    role: user.role,
    as_of: "2026-01-01T00:00:00Z",
    metrics: { accessible_cases: 0, registered_by_me: 0, drafts_by_me: 0, assigned_to_me: 0, supervised_by_me: 0 },
    status_counts: {},
    recent_cases: [],
  } }));
  let refreshCalls = 0;
  await page.route("**/api/auth/refresh", (route) => {
    refreshCalls += 1;
    return refreshCalls === 2
      ? route.fulfill({ status: 401, json: { detail: "Refresh expired" } })
      : route.fulfill({ json: { access_token: `fresh-token-${refreshCalls}`, expires_in: 900 } });
  });
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: catalogue }));
  await page.route("**/api/cases/assignees", (route) => route.fulfill({ json: [] }));
  await page.route(/\/api\/cases(?:\/.*)?$/, async (route) => {
    const request = route.request();
    if (request.url().endsWith("/catalogues") || request.url().endsWith("/assignees")) return route.fallback();
    if (request.method() === "POST" && request.url().endsWith("/api/cases")) {
      if (!sessionExpiredOnce) { sessionExpiredOnce = true; return route.fulfill({ status: 401, json: { detail: "Expired" } }); }
      createdBody = request.postDataJSON();
      return route.fulfill({ status: 201, json: { id: "recovered-draft", status: "DRAFT", registration_step: createdBody.registration_step, version: 1, ...createdBody, registrar_id: user.id, attachments: [], legal_sources: [], affected_parties: [], correspondence: [] } });
    }
    if (request.method() === "GET") return route.fulfill({ json: [] });
    return route.fulfill({ status: 401, json: { detail: "Expired" } });
  });

  await page.goto("/cases/new");
  await page.getByLabel("Date received").fill("2026-11-30");
  await page.getByLabel("How was the request received?").selectOption("EMAIL");
  await page.getByRole("button", { name: /Continue/ }).click();
  await expect(page).toHaveURL(/\/login\?reason=session-expired/, { timeout: 8000 });
  const checkpoint = await page.evaluate(() => JSON.parse(sessionStorage.getItem("umurage_case_recovery_v1") ?? "null"));
  expect(checkpoint).toBeNull();
  const storedValues = await page.evaluate(() => {
    const values: string[] = [];
    for (const storage of [window.localStorage, window.sessionStorage]) {
      for (let index = 0; index < storage.length; index += 1) {
        const key = storage.key(index);
        if (key) values.push(storage.getItem(key) ?? "");
      }
    }
    return values;
  });
  expect(storedValues.join("\n")).not.toContain("signed-in-token");

  await page.waitForLoadState("networkidle");
  await page.getByLabel("Email").fill(user.email);
  await page.getByLabel("Password", { exact: true }).fill("UMURAGE-Local-Test-Only-2026!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByText(/Unsaved case changes from your previous session/)).toHaveCount(0);
  expect(createdBody).toEqual({});
});

test("keeps a recovery copy when the server is temporarily unavailable during draft creation", async ({ page }) => {
  let posts = 0;
  let lastTitle = "";
  await mockAuthenticatedSession(page, user);
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: catalogue }));
  await page.route("**/api/cases/assignees", (route) => route.fulfill({ json: [] }));
  await page.route(/\/api\/cases(?:\/.*)?$/, async (route) => {
    const request = route.request();
    if (request.url().endsWith("/catalogues") || request.url().endsWith("/assignees")) return route.fallback();
    if (request.method() === "POST" && request.url().endsWith("/api/cases")) {
      posts += 1;
      lastTitle = request.postDataJSON().received_date;
      if (posts === 1) return route.fulfill({ status: 503, json: { detail: "Temporary failure" } });
      return route.fulfill({ status: 201, json: { id: "retry-draft", status: "DRAFT", registration_step: 0, version: 1, ...request.postDataJSON(), registrar_id: user.id, attachments: [], legal_sources: [], affected_parties: [], correspondence: [] } });
    }
    if (request.method() === "GET") return route.fulfill({ json: [] });
    return route.fulfill({ status: 200, json: [] });
  });
  await page.goto("/cases/new");
  await page.getByLabel("Date received").fill("2026-11-30");
  await page.getByLabel("How was the request received?").selectOption("EMAIL");
  await expect(page.getByText("Changes not saved.")).toBeVisible({ timeout: 8000 });
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByText(/Saved at/)).toBeVisible({ timeout: 8000 });
  expect(posts).toBeGreaterThanOrEqual(2);
  expect(lastTitle).toBe("2026-11-30");
});

test("session expiry leaves the recovery banner hidden and reopening a draft uses its saved server version", async ({ page }) => {
  const caseId = "versioned-recovery-case";
  const record = (version: number, title: string) => ({ ...emptyCase, id: caseId, reference: null, status: "DRAFT", version, registration_step: 0, title, received_date: "2026-11-30", received_channel: "EMAIL", description: "Server saved details", legal_question: "Server saved question", background_facts: "Server saved details", submitter_type: "INDIVIDUAL", submitter_name: "Chantal Mukamana", email: "chantal.mukamana@umurage.test", registrar_id: user.id, created_at: "2026-11-30T00:00:00Z", updated_at: "2026-11-30T00:00:00Z", attachments: [], legal_sources: [], affected_parties: [], correspondence: [] });
  let refreshCalls = 0;
  let patches = 0;
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: user }));
  await page.route("**/api/auth/login", (route) => route.fulfill({ json: { access_token: "signed-in-token", token_type: "bearer", expires_in: 900 } }));
  await page.route("**/api/auth/refresh", (route) => {
    refreshCalls += 1;
    return refreshCalls === 2
      ? route.fulfill({ status: 401, json: { detail: "Refresh expired" } })
      : route.fulfill({ json: { access_token: `fresh-token-${refreshCalls}`, expires_in: 900 } });
  });
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({ json: {
    role: user.role,
    as_of: "2026-01-01T00:00:00Z",
    metrics: { accessible_cases: 0, registered_by_me: 0, drafts_by_me: 0, assigned_to_me: 0, supervised_by_me: 0 },
    status_counts: {},
    recent_cases: [],
  } }));
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: catalogue }));
  await page.route("**/api/cases/assignees", (route) => route.fulfill({ json: [] }));
  await page.route(/\/api\/cases(?:\/.*)?$/, async (route) => {
    if (route.request().url().endsWith("/catalogues") || route.request().url().endsWith("/assignees")) return route.fallback();
    if (route.request().method() === "GET") {
      const recovering = await page.evaluate(() => new URLSearchParams(window.location.search).get("recover") === "1");
      return route.fulfill({ json: recovering ? record(2, "Server's newer title") : record(1, "Original server title") });
    }
    if (route.request().method() === "PATCH") { patches += 1; return route.fulfill({ status: 401, json: { detail: "Expired" } }); }
    return route.fulfill({ json: [] });
  });
  await page.goto(`/cases/${caseId}/edit`);
  await page.getByLabel("Date received").fill("2026-12-01");
  await expect(page).toHaveURL(/\/login\?reason=session-expired/);
  await page.getByLabel("Email").fill(user.email);
  await page.getByLabel("Password", { exact: true }).fill("UMURAGE-Local-Test-Only-2026!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByText(/Unsaved case changes from your previous session/)).toHaveCount(0);
  expect(patches).toBe(1);

  await page.goto(`/cases/${caseId}/edit`);
  await expect(page.getByLabel("Date received")).toHaveValue("2026-11-30");
  expect(patches).toBe(1);
});
