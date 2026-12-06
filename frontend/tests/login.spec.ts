import { expect, test } from "@playwright/test";

test("shows validation for an invalid login", async ({ page }) => {
  await page.goto("/login");
  const logo = page.getByRole("img", { name: "Rwanda Revenue Authority — Taxes for Growth and Development" });
  await expect(logo).toBeVisible();
  await expect(logo).not.toHaveAttribute("src", /\/_next\/image/);
  await expect.poll(() => logo.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Sign in" }).click();
  const validationToast = page.getByRole("alert");
  await expect(validationToast).toContainText("Enter your email address.");
  await expect(validationToast).toContainText("Password must be at least 12 characters.");
  await expect(page.getByText(/Contact your authorized UMURAGE administrator/)).toBeVisible();
});

test("shows a generic credential error for rejected sign-in", async ({ page }) => {
  await page.route("**/api/auth/login", (route) => route.fulfill({
    status: 401,
    contentType: "application/json",
    body: JSON.stringify({ detail: "Invalid credentials" }),
  }));
  await page.goto("/login");
  await page.getByLabel("Email").fill("unknown@example.test");
  await page.getByLabel("Password", { exact: true }).fill("incorrect-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Email or password is incorrect. Check your details and try again.", { exact: true })).toBeVisible();
});

test("distinguishes a sign-in service failure from invalid credentials", async ({ page }) => {
  await page.route("**/api/auth/login", (route) => route.fulfill({
    status: 503,
    contentType: "application/json",
    body: JSON.stringify({ detail: "Database unavailable" }),
  }));
  await page.goto("/login");
  await page.getByLabel("Email").fill("sample.user@example.test");
  await page.getByLabel("Password", { exact: true }).fill("SAMPLE-long-test-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Sign-in is temporarily unavailable. Check your connection and try again shortly.", { exact: true })).toBeVisible();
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
