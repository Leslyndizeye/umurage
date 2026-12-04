import { defineConfig, devices } from "@playwright/test";

const port = process.env.UMURAGE_E2E_PORT ?? "3000";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: "on-first-retry",
  },
  webServer: {
    // Run Next directly so Playwright owns the server process on Windows too.
    command: `node ./node_modules/next/dist/bin/next dev --hostname 127.0.0.1 --port ${port}`,
    url: `http://127.0.0.1:${port}`,
    // Reuse an explicitly started development server to avoid Windows shell
    // process-tree teardown hangs in the pinned Playwright 1.49 runner.
    reuseExistingServer: true,
    timeout: 120_000,
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], channel: "msedge" },
    },
  ],
});
