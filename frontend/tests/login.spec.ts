import { expect, test } from "@playwright/test";

test("shows validation for an invalid login", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Enter your email address.")).toBeVisible();
  await expect(page.getByText("Password must be at least 12 characters.")).toBeVisible();
});

test("submits valid credentials and opens dashboard", async ({ page }) => {
  await page.route("**/api/auth/login", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ access_token: "sample-token", token_type: "bearer", expires_in: 900 }),
    });
  });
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
  await page.route("**/api/dashboard/overview", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        role: "ADMIN",
        as_of: "2026-12-01T10:00:00Z",
        metrics: { accessible_cases: 0, registered_by_me: 0, drafts_by_me: 0, assigned_to_me: 0, supervised_by_me: 0, total_users: 1 },
        status_counts: {},
        workflow_counts: {},
        recent_cases: [],
      }),
    });
  });

  await page.goto("/login");
  await page.getByLabel("Email").fill("diane.uwera@umurage.test");
  await page.getByLabel("Password", { exact: true }).fill("UMURAGE-Local-Test-Only-2026!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole("heading", { name: "Overview", exact: true })).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem("umurage_access_token"))).toBeNull();
});
