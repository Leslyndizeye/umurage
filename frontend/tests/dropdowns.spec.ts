import { expect, test } from "@playwright/test";
import { mockAuthenticatedSession } from "./auth-fixtures";

const user = {
  id: "00000000-0000-0000-0000-000000000001",
  email: "aline.uwimana@umurage.test",
  full_name: "Aline Uwimana",
  role: "ASSIGNED_STAFF",
  department_id: null,
  is_active: true,
  is_sample: true,
};

async function openWorkspace(page: import("@playwright/test").Page) {
  await mockAuthenticatedSession(page, user);
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/auth/me" || path === "/api/auth/refresh") return route.fallback();
    if (path === "/api/cases/catalogues") return route.fulfill({ json: { departments: [], organizational_units: [], legal_work_categories: [], request_types: [], tax_regimes: [], tax_types: [], tax_topics: [] } });
    return route.fulfill({ json: [] });
  });
  await page.goto("/cases");
  await expect(page.locator(".cases-title")).toBeVisible();
}

test("account dropdown opens, supports keyboard dismissal, and preserves native filter selects", async ({ page }) => {
  await openWorkspace(page);
  const trigger = page.getByRole("button", { name: /Account menu for/ });
  await trigger.click();
  const menu = page.getByRole("menu", { name: "Account" });
  await expect(menu).toBeVisible();
  await expect(menu.getByText("aline.uwimana@umurage.test")).toBeVisible();
  await page.screenshot({ path: "screenshots/dropdown-account-desktop-open.png", fullPage: true });

  await trigger.focus();
  await page.keyboard.press("ArrowUp");
  await expect(page.getByRole("menuitem", { name: "Log out" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(trigger).toHaveAttribute("aria-expanded", "false");
  await expect(page.locator(".user-menu-panel")).toHaveClass(/user-menu-panel-closing/);
  await expect(page.locator(".user-menu-panel")).toHaveCount(0);
  await page.screenshot({ path: "screenshots/dropdown-account-desktop-closed.png", fullPage: true });

  const sourceFilter = page.locator(".cases-filter-select").first();
  await sourceFilter.selectOption("INTERNAL");
  await expect(sourceFilter).toHaveValue("INTERNAL");
  await sourceFilter.selectOption("EXTERNAL");
  await expect(sourceFilter).toHaveValue("EXTERNAL");
});

test("account menu respects reduced motion and fits on a narrow screen", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 390, height: 844 });
  await openWorkspace(page);
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  const trigger = page.getByRole("button", { name: /Account menu for/ });
  await expect(trigger).toBeVisible();
  await trigger.click();
  const menu = page.getByRole("menu", { name: "Account" });
  await expect(menu).toBeVisible();
  const box = await menu.boundingBox();
  expect(box).not.toBeNull();
  expect(box!.x).toBeGreaterThanOrEqual(0);
  expect(box!.x + box!.width).toBeLessThanOrEqual(390);
  expect(parseFloat(await menu.evaluate((element) => getComputedStyle(element).animationDuration))).toBeLessThan(0.001);
  await page.screenshot({ path: "screenshots/dropdown-account-mobile-open.png", fullPage: true });
});
