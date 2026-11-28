import { expect, test } from "playwright/test";

test("department catalogue renders API data", async ({ page }) => {
  await page.addInitScript(() => {
    window.sessionStorage.setItem("umurage_access_token", "sample-token");
  });
  await page.route("**/api/auth/me", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        id: "00000000-0000-0000-0000-000000000001",
        email: "commissioner@example.test",
        full_name: "SAMPLE — Commissioner",
        role: "COMMISSIONER",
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
            name: "SAMPLE — Placeholder Department",
            code: "SAMPLE-PD",
            is_active: true,
            is_sample: true,
          },
        ]),
      });
    } else {
      await route.continue();
    }
  });

  await page.goto("/admin/departments");
  await expect(page.getByText("SAMPLE — Placeholder Department")).toBeVisible();
});
