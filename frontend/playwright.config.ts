import { defineConfig, devices } from "@playwright/test";

// spec 001 design §6/§7: end-to-end tests against the running compose stack.
// The stack is started by `ci/scripts/e2e.sh` (`docker compose up --wait`), not by Playwright's
// `webServer`, so the tests see exactly the images CI builds.
// Base URL: PLAYWRIGHT_BASE_URL wins; otherwise the compose web port on 127.0.0.1 (IPv4: the
// ports are bound to 127.0.0.1 only, and Windows may resolve `localhost` to ::1).
const webPort = process.env.WEB_PORT ?? "3000";
const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? `http://127.0.0.1:${webPort}`;
const isCI = Boolean(process.env.CI);

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  forbidOnly: isCI,
  retries: isCI ? 2 : 0,
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: [
    ["list"],
    ["html", { open: "never", outputFolder: "playwright-report" }],
    // Spec 002 publishes this JUnit file to Jenkins.
    ["junit", { outputFile: "test-results/junit/e2e.xml" }],
  ],
  // Traces, screenshots and other artefacts; the JUnit file lives under test-results/junit.
  outputDir: "test-results/artifacts",
  use: {
    baseURL,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    navigationTimeout: 15_000,
    actionTimeout: 10_000,
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
