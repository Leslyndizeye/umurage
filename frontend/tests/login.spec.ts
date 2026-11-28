import { expect, test } from "playwright/test";

test("shows validation for an invalid login", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Email is required")).toBeVisible();
  await expect(page.getByText("Password must be at least 12 characters")).toBeVisible();
});

test("submits valid credentials and opens department catalogue", async ({ page }) => {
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
        email: "sample.assigned@example.test",
        full_name: "SAMPLE — Assigned Staff",
        role: "ASSIGNED_STAFF",
        department_id: null,
        is_active: true,
        is_sample: true,
      }),
    });
  });

  await page.goto("/login");
  await page.getByLabel("Email").fill("sample.assigned@example.test");
  await page.getByLabel("Password").fill("SAMPLE-Only-Password-123");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/admin\/departments/);
});
