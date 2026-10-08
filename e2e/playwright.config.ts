import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests against a running Cronobit (scripts/e2e.sh starts an isolated stack on
 * :8091). The extension is the e2e build (`build:e2e`), loaded into Playwright's Chromium.
 */
export const BASE_URL = process.env.E2E_BASE_URL ?? "http://localhost:8091";

export default defineConfig({
  testDir: "./tests",
  globalSetup: "./global-setup.ts",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : [["list"]],
  use: {
    baseURL: BASE_URL,
    locale: "es-ES",
    timezoneId: "America/Managua",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "web", testMatch: /web\.spec\.ts/, use: { ...devices["Desktop Chrome"] } },
    { name: "extension", testMatch: /extension\.spec\.ts/ },
  ],
});
