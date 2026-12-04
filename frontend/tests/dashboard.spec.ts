import { expect, test } from "@playwright/test";
import { mockAuthenticatedSession } from "./auth-fixtures";

const sampleUser = {
  id: "00000000-0000-0000-0000-000000000001",
  email: "aline.uwimana@umurage.test",
  full_name: "Aline Uwimana",
  role: "ASSIGNED_STAFF",
  department_id: null,
  is_active: true,
  is_sample: true,
};
const adminUser = { ...sampleUser, id: "00000000-0000-0000-0000-000000000003", full_name: "SAMPLE Admin", role: "ADMIN" };

test("dashboard presents only the permission-scoped overview returned by the API", async ({ page }) => {
  await mockAuthenticatedSession(page, sampleUser);
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      role: "ASSIGNED_STAFF",
      as_of: "2026-11-29T10:00:00Z",
      metrics: { accessible_cases: 1, registered_by_me: 1, drafts_by_me: 0, assigned_to_me: 1, supervised_by_me: 0 },
      status_counts: { ASSIGNED: 1 },
      recent_cases: [{ id: "00000000-0000-0000-0000-000000000002", reference: "UM-2026-001", title: "VAT input credit review", request_type: "Tax legal interpretation", status: "ASSIGNED", updated_at: "2026-11-28T10:00:00Z" }],
    }),
  }));

  await page.goto("/dashboard");
  const logo = page.getByRole("img", { name: "Rwanda Revenue Authority" });
  await expect(logo).toBeVisible();
  await expect(logo).not.toHaveAttribute("src", /\/_next\/image/);
  await expect.poll(() => logo.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  await expect(page.getByRole("heading", { name: /My Recent Cases/ })).toBeVisible();
  await expect(page.getByRole("link", { name: "UM-2026-001" })).toBeVisible();
  await expect(page.getByText("Assigned to me")).toBeVisible();
  await expect(page.getByText("Awaiting my review")).toHaveCount(0);
  await page.setViewportSize({ width: 1440, height: 1200 });
  await page.screenshot({ path: "screenshots/dashboard-desktop.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 1200 });
  await page.screenshot({ path: "screenshots/dashboard-mobile.png", fullPage: true });
});

test("dashboard handles an empty case set without adding sample totals", async ({ page }) => {
  await mockAuthenticatedSession(page, sampleUser);
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ role: "ASSIGNED_STAFF", as_of: "2026-11-29T10:00:00Z", metrics: { accessible_cases: 0, registered_by_me: 0, drafts_by_me: 0, assigned_to_me: 0, supervised_by_me: 0 }, status_counts: {}, recent_cases: [] }),
  }));

  await page.goto("/dashboard");
  await expect(page.getByText("No accessible cases yet. Start a registration to create a draft.")).toBeVisible();
  await expect(page.getByText("0", { exact: true }).first()).toBeVisible();
});

test("dashboard workload and draft cards open the matching case filters", async ({ page }) => {
  await mockAuthenticatedSession(page, sampleUser);
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      role: "ASSIGNED_STAFF",
      as_of: "2026-12-02T10:00:00Z",
      metrics: { accessible_cases: 4, registered_by_me: 1, drafts_by_me: 2, assigned_to_me: 3, supervised_by_me: 0 },
      status_counts: { ASSIGNED: 3, DRAFT: 2 },
      workflow_counts: {},
      recent_cases: [],
    }),
  }));

  await page.goto("/dashboard");
  await expect(page.getByRole("link", { name: /My Drafts: 2/ })).toHaveAttribute("href", "/cases?status=DRAFT");
  await expect(page.getByRole("link", { name: /Assigned to me: 3/ })).toHaveAttribute("href", "/cases?scope=assigned");
  await expect(page.getByRole("link", { name: /Cases in my scope: 4/ })).toHaveAttribute("href", "/cases");
});

test("My Cases reads the dashboard draft filter and shows the user's draft", async ({ page }) => {
  await mockAuthenticatedSession(page, sampleUser);
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: {} }));
  await page.route(/\/api\/cases(?:\?.*)?$/, (route) => {
    expect(new URL(route.request().url()).searchParams.get("state")).toBe("DRAFT");
    return route.fulfill({ json: [{
      id: "my-draft", reference: null, status: "DRAFT", workflow_stage: null, registration_step: 2,
      source: "INTERNAL", title: "Saved registration", request_type: "Legal advice",
      assigned_officer_name: null, registrar_id: sampleUser.id, updated_at: "2026-12-02T09:00:00Z",
    }] });
  });

  await page.goto("/cases?status=DRAFT");
  await expect(page.getByRole("heading", { name: "My Cases" })).toBeVisible();
  await expect(page.getByText("Unsubmitted registrations")).toBeVisible();
  await expect(page.getByText("Saved registration")).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Filter by case status" })).toHaveValue("DRAFT");
});

test("supervisor dashboard counts only cases currently awaiting supervisor review", async ({ page }) => {
  await mockAuthenticatedSession(page, { ...sampleUser, role: "SUPERVISOR" });
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      role: "SUPERVISOR",
      as_of: "2026-12-01T10:00:00Z",
      metrics: { accessible_cases: 3, registered_by_me: 0, drafts_by_me: 0, assigned_to_me: 0, supervised_by_me: 3 },
      status_counts: { UNDER_REVIEW: 3 },
      workflow_counts: { SUPERVISOR: 1, DIRECTOR: 2 },
      recent_cases: [],
    }),
  }));

  await page.goto("/dashboard");
  await expect(page.getByText("Awaiting my review")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Review cases awaiting your decision" })).toBeVisible();
  await expect(page.getByText("1 case is waiting at your review stage.")).toBeVisible();
});

test("admin dashboard shows drafts with owner and registration stage", async ({ page }) => {
  await mockAuthenticatedSession(page, adminUser);
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      role: "ADMIN",
      as_of: "2026-12-02T10:00:00Z",
      metrics: { accessible_cases: 2, registered_by_me: 0, drafts_by_me: 2, assigned_to_me: 0, supervised_by_me: 0, total_users: 3 },
      status_counts: { REGISTERED: 1, DRAFT: 1 },
      recent_cases: [
        { id: "draft-case", reference: null, title: "SAMPLE Admin-visible draft", request_type: "SAMPLE request", status: "DRAFT", updated_at: "2026-12-02T09:00:00Z", registrar_name: "SAMPLE Staff Owner", registration_step: 2 },
        { id: "registered-case", reference: "UMG-SAMPLE-002", title: "SAMPLE Submitted case", request_type: "SAMPLE request", status: "REGISTERED", updated_at: "2026-12-02T08:00:00Z" },
      ],
    }),
  }));

  await page.goto("/dashboard");
  await expect(page.getByRole("link", { name: "All Cases" }).first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Recent Cases" })).toBeVisible();
  await expect(page.getByText("UMG-SAMPLE-002")).toBeVisible();
  await expect(page.getByText("SAMPLE Admin-visible draft")).toBeVisible();
  await expect(page.getByText("SAMPLE Staff Owner")).toBeVisible();
  await expect(page.getByText("Step 3 of 5 · What exactly do you want the Legal Department to do for you?")).toBeVisible();
  await expect(page.getByText("Drafts in system")).toBeVisible();
  await expect(page.getByText("My Drafts", { exact: true })).toHaveCount(0);
  await expect(page.getByText("My Cases", { exact: true })).toHaveCount(0);
});

test("admin case list shows drafts with owner and registration stage", async ({ page }) => {
  await mockAuthenticatedSession(page, adminUser);
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: {} }));
  await page.route(/\/api\/cases(?:\?.*)?$/, (route) => route.fulfill({
    json: [
      { id: "draft-case", reference: null, title: "SAMPLE Admin-visible draft", status: "DRAFT", source: "EXTERNAL", registration_step: 2, registrar_name: "SAMPLE Staff Owner", updated_at: "2026-12-02T09:00:00Z" },
      { id: "registered-case", reference: "UMG-SAMPLE-002", title: "SAMPLE Submitted case", status: "REGISTERED", source: "EXTERNAL", updated_at: "2026-12-02T08:00:00Z" },
    ],
  }));

  await page.goto("/cases");
  await expect(page.getByRole("heading", { name: "All Cases" })).toBeVisible();
  await expect(page.getByText("2 cases in the system")).toBeVisible();
  await expect(page.getByText("SAMPLE Submitted case")).toBeVisible();
  await expect(page.getByText("SAMPLE Admin-visible draft")).toBeVisible();
  await expect(page.getByText("SAMPLE Staff Owner")).toBeVisible();
  await expect(page.getByText("Step 3 of 5")).toBeVisible();
  await expect(page.getByRole("option", { name: "Draft" })).toBeAttached();
  await expect(page.getByText("My Cases", { exact: true })).toHaveCount(0);
});

test("sidebar account menu remains readable at desktop and narrow widths", async ({ page }) => {
  await mockAuthenticatedSession(page, sampleUser);
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ role: "ASSIGNED_STAFF", as_of: "2026-11-29T10:00:00Z", metrics: { accessible_cases: 0, registered_by_me: 0, drafts_by_me: 0, assigned_to_me: 0, supervised_by_me: 0 }, status_counts: {}, recent_cases: [] }),
  }));

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/dashboard");
  const trigger = page.getByRole("button", { name: "Account menu for Aline Uwimana" });
  await expect(trigger).toHaveAttribute("aria-expanded", "false");
  await page.screenshot({ path: "screenshots/account-menu-desktop-closed.png", fullPage: true });
  await trigger.click();
  const menu = page.getByRole("menu", { name: "Account" });
  await expect(menu).toBeVisible();
  await expect(menu.getByText("Aline Uwimana", { exact: true })).toBeVisible();
  await expect(menu.getByText("aline.uwimana@umurage.test", { exact: true })).toBeVisible();
  await expect(menu.getByText("assigned staff", { exact: true })).toBeVisible();
  await expect(menu.getByRole("menuitem", { name: "Log out" })).toBeVisible();
  const panel = menu.locator(".user-menu-identity");
  await expect(panel.locator(".user-menu-name")).toHaveCSS("color", "rgb(30, 36, 40)");
  await expect(panel.locator(".user-menu-email")).toHaveCSS("color", "rgb(98, 107, 112)");
  await page.screenshot({ path: "screenshots/account-menu-desktop-open.png", fullPage: true });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  const mobileTrigger = page.getByRole("button", { name: "Account menu for Aline Uwimana" });
  await mobileTrigger.click();
  const mobileMenu = page.getByRole("menu", { name: "Account" });
  await expect(mobileMenu).toBeVisible();
  await expect(mobileMenu).toHaveCSS("background-color", "rgb(255, 255, 255)");
  await expect(mobileMenu).toHaveCSS("opacity", "1");
  await page.screenshot({ path: "screenshots/account-menu-mobile-open.png", fullPage: true });
});
