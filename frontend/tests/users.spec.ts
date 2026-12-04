import { expect, test } from "@playwright/test";
import { mockAuthenticatedSession } from "./auth-fixtures";

const admin = {
  id: "00000000-0000-0000-0000-000000000001",
  email: "sample.admin@example.test",
  full_name: "SAMPLE Admin",
  role: "ADMIN",
  department_id: "00000000-0000-0000-0000-000000000101",
  is_active: true,
  is_sample: true,
};

const legalDepartment = {
  id: "00000000-0000-0000-0000-000000000101",
  name: "Legal Services and Board Affairs Department",
  code: "LEGAL",
  is_active: true,
  is_sample: false,
  parent_id: null,
  unit_type: "DEPARTMENT",
  verification_status: "AWAITING_CONFIRMATION",
};

test("admin user department controls are locked to the Legal Department", async ({ page }) => {
  await mockAuthenticatedSession(page, admin);
  await page.route("**/api/users/", (route) => route.fulfill({
    json: [{
      id: "00000000-0000-0000-0000-000000000201",
      email: "sample.staff@example.test",
      full_name: "SAMPLE Staff",
      role: "ASSIGNED_STAFF",
      department_id: legalDepartment.id,
      is_active: true,
      is_sample: true,
      invitation_pending: false,
    }],
  }));
  await page.route("**/api/users/audit", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/departments/", (route) => route.fulfill({
    json: [
      legalDepartment,
      { ...legalDepartment, id: "00000000-0000-0000-0000-000000000102", name: "Customs Services Department", code: "CSD" },
      { ...legalDepartment, id: "00000000-0000-0000-0000-000000000103", name: "Finance Department", code: "FINANCE" },
      { ...legalDepartment, id: "00000000-0000-0000-0000-000000000104", name: "Domestic Taxes Department", code: "DTD" },
    ],
  }));

  await page.goto("/admin/users");

  const inviteDepartment = page.getByRole("combobox", { name: "Department", exact: true });
  await expect(inviteDepartment).toBeDisabled();
  await expect(inviteDepartment.locator("option")).toHaveCount(1);
  await expect(inviteDepartment.locator("option")).toHaveText("Legal Services and Board Affairs Department");

  const accounts = page.locator(".admin-user-table");
  await expect(accounts).toHaveCSS("table-layout", "fixed");
  const accountRow = accounts.locator("tbody tr").first();
  await expect(accountRow.locator("select")).toHaveCount(0);
  await expect(accountRow.getByText("Assigned Staff")).toBeVisible();
  await expect(accountRow.getByText("Legal Services and Board Affairs Department")).toBeVisible();
  await expect(accounts.getByRole("button", { name: "Deactivate" })).toBeVisible();
  await expect(accounts.getByRole("button", { name: "Reset password" })).toBeVisible();
  await expect(accounts.getByRole("button", { name: "Delete user SAMPLE Staff" })).toBeVisible();
  const widths = ["w-[25%]", "w-[20%]", "w-[25%]", "w-[10%]", "w-[20%]"];
  for (const [index, width] of widths.entries()) {
    const columnClass = new RegExp(width.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    await expect(accounts.locator("thead th").nth(index)).toHaveClass(columnClass);
    await expect(accountRow.locator("td").nth(index)).toHaveClass(columnClass);
    await expect(accountRow.locator("td").nth(index)).toHaveClass(/py-3/);
    await expect(accountRow.locator("td").nth(index)).toHaveClass(/px-4/);
    await expect(accountRow.locator("td").nth(index)).toHaveClass(/align-middle/);
  }
  const actions = accountRow.locator("td").nth(4).locator("div");
  await expect(actions).toHaveClass(/flex items-center justify-end gap-2/);
  await expect(actions).toHaveCSS("flex-wrap", "nowrap");
  await expect(actions.getByRole("button", { name: "Deactivate" })).toHaveClass(/text-xs/);
  await expect(actions.getByRole("button", { name: "Reset password" })).toHaveClass(/rounded-md/);
  const actionCell = await accountRow.locator("td").nth(4).boundingBox();
  const actionBoxes = await Promise.all((await actions.getByRole("button").all()).map((button) => button.boundingBox()));
  expect(actionCell).not.toBeNull();
  expect(actionBoxes.every((box) => box !== null)).toBe(true);
  const actionTops = actionBoxes.map((box) => box?.y ?? 0);
  expect(Math.max(...actionTops) - Math.min(...actionTops)).toBeLessThan(8);
  expect(Math.max(...actionBoxes.map((box) => (box?.x ?? 0) + (box?.width ?? 0)))).toBeLessThanOrEqual((actionCell?.x ?? 0) + (actionCell?.width ?? 0));
});
