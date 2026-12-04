import { expect, test } from "@playwright/test";

test("admin can view department catalogue", async ({ page }) => {
  await page.route("**/api/auth/refresh", (route) => route.fulfill({ json: { access_token: "sample-access-token", expires_in: 900 } }));
  await page.route("**/api/auth/me", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        id: "00000000-0000-0000-0000-000000000001",
        email: "diane.uwera@umurage.test",
        full_name: "Diane Uwera",
        role: "ADMIN",
        department_id: null,
        is_active: true,
        is_sample: true,
      }),
    });
  });
  await page.route("**/api/departments/", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "00000000-0000-0000-0000-000000000002",
            name: "Domestic Taxes Department",
            code: "DTD-TEST",
            is_active: true,
            is_sample: true,
            parent_id: null,
            unit_type: "DEPARTMENT",
            verification_status: "AWAITING_CONFIRMATION",
          },
        ]),
      });
    } else {
      await route.continue();
    }
  });
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ role: "ASSIGNED_STAFF", as_of: "2026-11-29T10:00:00Z", metrics: { accessible_cases: 0, registered_by_me: 0, drafts_by_me: 0, assigned_to_me: 0, supervised_by_me: 0 }, status_counts: {}, recent_cases: [] }),
  }));

  await page.goto("/admin/departments");
  await expect(page.getByRole("heading", { name: "Add organizational unit" })).toBeVisible();
  await expect(page.getByText("Domestic Taxes Department")).toBeVisible();
});

test("assigned staff sees access denied without department controls", async ({ page }) => {
  await page.route("**/api/auth/refresh", (route) => route.fulfill({ json: { access_token: "sample-access-token", expires_in: 900 } }));
  await page.route("**/api/auth/me", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        id: "00000000-0000-0000-0000-000000000003",
        email: "aline.uwimana@umurage.test",
        full_name: "Aline Uwimana",
        role: "ASSIGNED_STAFF",
        department_id: null,
        is_active: true,
        is_sample: true,
      }),
    });
  });
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ role: "ASSIGNED_STAFF", as_of: "2026-11-29T10:00:00Z", metrics: { accessible_cases: 0, registered_by_me: 0, drafts_by_me: 0, assigned_to_me: 0, supervised_by_me: 0 }, status_counts: {}, recent_cases: [] }),
  }));

  await page.goto("/admin/departments");
  await expect(page.getByRole("heading", { name: "Access Denied" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Add organizational unit" })).toHaveCount(0);
  await expect(page.getByRole("table")).toHaveCount(0);
  await page.getByRole("button", { name: "Return to dashboard" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole("heading", { name: /Good (morning|afternoon|evening), Aline/ })).toBeVisible();
});
