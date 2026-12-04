import type { Page } from "@playwright/test";

export async function mockAuthenticatedSession(page: Page, user: unknown, token = "sample-access-token") {
  await page.route("**/api/auth/refresh", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ access_token: token, token_type: "bearer", expires_in: 900 }),
  }));
  await page.route("**/api/auth/me", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify(user),
  }));
  // CaseWorkspace requests the staff assignment catalogue while mounting a
  // new or editable registration. Keep this endpoint inside the test fixture
  // so tests never fall through to whichever backend happens to be on :8000.
  await page.route("**/api/cases/assignees", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: "[]",
  }));
}
