import { expect, test } from "@playwright/test";
import { mockAuthenticatedSession } from "./auth-fixtures";

const admin = {
  id: "00000000-0000-0000-0000-000000000001",
  email: "audit.admin@example.test",
  full_name: "SAMPLE Audit Admin",
  role: "ADMIN",
  department_id: null,
  is_active: true,
  is_sample: true,
};
const longEmail = "sample.legal.officer.with.a.long.name@example.test";

test("Admin Audit Log searches, filters and pages through actions", async ({ page }) => {
  await mockAuthenticatedSession(page, admin);
  let requestedUrl = "";
  await page.route("**/api/admin/audit-logs**", async (route) => {
    requestedUrl = route.request().url();
    const url = new URL(requestedUrl);
    const filtered = url.searchParams.get("action_type") === "OPINION_SUBMITTED";
    const longTitle = `SAMPLE — ${"A very long legal document title ".repeat(20)}`;
    await route.fulfill({ json: {
      items: [
        {
          id: "audit-row-1",
          timestamp: "2026-12-04T11:32:00Z",
          actor_name: "SAMPLE Legal Officer",
          action_type: filtered ? "OPINION_SUBMITTED" : "ARTICLE_EXTRACTION_REFRESHED",
          entity_type: "Case",
          entity_reference: "UM-2026-SAMPLE-001",
          details: { workflow_stage: "ASSIGNED_STAFF", document_title: longTitle },
        },
        {
          id: "audit-row-2",
          timestamp: "2026-12-04T11:31:00Z",
          actor_name: "SAMPLE Second Officer",
          action_type: "AUTH_LOGIN",
          entity_type: "User",
          entity_reference: longEmail,
          details: { email: longEmail },
        },
      ],
      page: Number(url.searchParams.get("page") ?? 1),
      page_size: 25,
      total: 31,
      pages: 2,
      action_types: ["ARTICLE_EXTRACTION_REFRESHED", "OPINION_SUBMITTED"],
    } });
  });
  await page.goto("/admin/audit");
  await expect(page.getByRole("main").getByRole("heading", { name: "Audit Log" })).toBeVisible();
  await expect(page.getByText("UM-2026-SAMPLE-001")).toBeVisible();
  await expect(page.getByText("SAMPLE Legal Officer")).toBeVisible();
  const table = page.locator(".audit-log-table");
  await expect(table).toHaveClass(/table-fixed/);
  await expect(table).toHaveCSS("table-layout", "fixed");
  await expect(page.locator(".overflow-x-auto").filter({ has: table })).toHaveCSS("overflow-x", "auto");
  const widths = ["w-[15%]", "w-[20%]", "w-[15%]", "w-[20%]", "w-[30%]"];
  for (const [index, width] of widths.entries()) {
    await expect(table.locator("thead th").nth(index)).toHaveClass(new RegExp(width.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  }
  const cells = table.locator("tbody tr").first().locator("td");
  await expect(cells).toHaveCount(5);
  for (const cell of await cells.all()) {
    await expect(cell).toHaveClass(/align-middle/);
    await expect(cell).toHaveClass(/px-4/);
    await expect(cell).toHaveClass(/py-2/);
  }
  for (const [index, width] of widths.entries()) {
    await expect(cells.nth(index)).toHaveClass(new RegExp(width.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  }
  const badge = table.getByText("ARTICLE_EXTRACTION_REFRESHED");
  await expect(badge).toHaveClass(/inline-block/);
  await expect(badge).toHaveClass(/truncate/);
  await expect(cells.nth(2)).toHaveClass(/truncate/);
  await expect(cells.nth(4)).toHaveClass(/truncate/);
  await expect(cells.nth(4)).toHaveAttribute("title", /SAMPLE — A very long legal document title/);
  const userRecord = table.locator("tbody tr").nth(1).locator("td").nth(3);
  await expect(userRecord).toHaveText(/User · sample\.legal\.officer/);
  await expect(userRecord).toHaveClass(/truncate/);
  await expect(userRecord).toHaveAttribute("title", `User · ${longEmail}`);
  await expect(userRecord).toHaveCSS("white-space", "nowrap");
  await expect(userRecord).toHaveCSS("overflow", "hidden");
  await expect(userRecord).toHaveCSS("text-overflow", "ellipsis");

  await page.getByLabel("Search by user or case reference").fill("UM-2026-SAMPLE-001");
  await page.getByRole("button", { name: "Search" }).click();
  await expect.poll(() => new URL(requestedUrl).searchParams.get("q")).toBe("UM-2026-SAMPLE-001");
  await page.getByLabel("Action type").selectOption("OPINION_SUBMITTED");
  await expect(page.getByRole("cell", { name: "OPINION_SUBMITTED" })).toBeVisible();
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect.poll(() => new URL(requestedUrl).searchParams.get("page")).toBe("2");
});
