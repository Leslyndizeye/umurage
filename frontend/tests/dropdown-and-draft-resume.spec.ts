import { expect, test } from "@playwright/test";
import { emptyCase } from "../features/cases/case-api";
import { mockAuthenticatedSession } from "./auth-fixtures";

const staff = { id: "00000000-0000-0000-0000-000000000001", email: "aline.uwimana@umurage.test", full_name: "Aline Uwimana", role: "ASSIGNED_STAFF", department_id: null, is_active: true, is_sample: true };
const caseId = "persisted-step-case";
const catalogues = {
  legal_work_categories: [], request_types: [], tax_regimes: [], tax_types: [], tax_topics: [],
  departments: [
    { id: "dept-a", name: "Domestic Taxes Department", unit_type: "DEPARTMENT", parent_id: null, code: "DTD", is_sample: true, verification_status: "PUBLIC_REFERENCE" },
    { id: "dept-b", name: "Customs Services Department", unit_type: "DEPARTMENT", parent_id: null, code: "CSD", is_sample: true, verification_status: "PUBLIC_REFERENCE" },
  ],
  organizational_units: [{ id: "unit-a", name: "Debt Management Division", unit_type: "DIVISION", parent_id: "dept-a", code: "DMD", is_sample: true, verification_status: "PUBLIC_REFERENCE" }], catalogue_notice: "Sample catalogue",
};

test("searchable catalogue combobox filters, selects and supports keyboard navigation", async ({ page }) => {
  await mockAuthenticatedSession(page, staff);
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: catalogues }));
  await page.route(/\/api\/cases(?:\/.*)?$/, (route) => {
    if (route.request().url().endsWith("/catalogues") || route.request().url().endsWith("/assignees")) return route.fallback();
    return route.request().method() === "GET" ? route.fulfill({ json: [] }) : route.fulfill({ status: 201, json: { ...emptyCase, id: caseId, version: 1, registration_step: 0, registrar_id: staff.id, attachments: [], legal_sources: [], affected_parties: [], correspondence: [] } });
  });
  await page.goto("/cases/new");
  await page.getByText("Internal RRA department").click();
  await page.getByLabel("Date received").fill("2026-11-30");
  await page.getByLabel("How was the request received?").selectOption("INTERNAL_CORRESPONDENCE");
  await page.getByRole("button", { name: /Continue/ }).click();
  const department = page.getByLabel("Requesting department");
  await department.click();
  const search = page.getByPlaceholder("Search departments");
  await search.fill("customs");
  await expect(page.getByRole("option")).toHaveCount(1);
  await search.press("ArrowDown");
  await search.press("Enter");
  await expect(department).toContainText("Customs Services Department");
  await department.click();
  await page.getByPlaceholder("Search departments").fill("domestic");
  await page.getByRole("option", { name: /Domestic Taxes Department/ }).click();
  const division = page.getByLabel("Division or unit");
  await division.click();
  await page.getByPlaceholder("Search divisions and units").fill("debt");
  await page.getByRole("option", { name: /Debt Management Division/ }).click();
});

test("restores the saved wizard step and entered values after reopening a draft", async ({ page }) => {
  let saved = { ...emptyCase, id: caseId, reference: null, status: "DRAFT", version: 1, registration_step: 0, registrar_id: staff.id, created_at: "2026-11-30T00:00:00Z", updated_at: "2026-11-30T00:00:00Z", attachments: [], legal_sources: [], affected_parties: [], correspondence: [] };
  await mockAuthenticatedSession(page, staff);
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: catalogues }));
  await page.route(new RegExp(`/api/cases/${caseId}(?:/.*)?$`), async (route) => {
    if (route.request().method() === "GET") return route.fulfill({ json: saved });
    if (route.request().method() === "PATCH") { saved = { ...saved, ...route.request().postDataJSON(), version: saved.version + 1 }; return route.fulfill({ json: saved }); }
    return route.fulfill({ status: 404, json: { detail: "Not found" } });
  });
  await page.route(/\/api\/cases(?:\/.*)?$/, async (route) => {
    const request = route.request();
    if (request.url().endsWith("/api/cases/catalogues") || request.url().endsWith("/api/cases/assignees")) return route.fallback();
    if (request.method() === "GET" && request.url().endsWith(`/api/cases/${caseId}`)) return route.fulfill({ json: saved });
    if (request.method() === "POST" && request.url().endsWith("/api/cases")) { saved = { ...saved, ...request.postDataJSON(), registration_step: 1, version: saved.version + 1 }; return route.fulfill({ status: 201, json: saved }); }
    if (request.method() === "PATCH") { const body = request.postDataJSON(); saved = { ...saved, ...body, version: saved.version + 1 }; return route.fulfill({ json: saved }); }
    if (request.method() === "GET") return route.fulfill({ json: [saved] });
    return route.fulfill({ json: saved });
  });
  await page.goto("/cases/new");
  await page.getByLabel("Date received").fill("2026-11-30");
  await page.getByLabel("How was the request received?").selectOption("EMAIL");
  await page.getByRole("button", { name: /Continue/ }).click();
  await expect(page.getByText("STEP 02 / 05")).toBeVisible();
  await expect.poll(() => saved.registration_step).toBe(1);
  await page.goto(`/cases/${caseId}/edit`);
  await expect(page.getByText("STEP 02 / 05")).toBeVisible();
  await page.getByRole("button", { name: "Previous step" }).click();
  await expect(page.getByText("STEP 01 / 05")).toBeVisible();
  await expect(page.getByLabel("Date received")).toHaveValue("2026-11-30");
});
