import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// CI runs on a laptop's Docker VM shared with Jenkins and the backend gate (SEN-44). Measured
// under that load, every step slows 5–15× (CPU stall up to 63%): a 0.3 s test took up to 5.65 s
// and failed the 5 s default. The per-test limit is a fast-feedback guard for local runs; in CI
// the stage's own 10-minute timeout is the real bound. Capping workers stops this stage from
// taking every CPU while the backend gate runs beside it.
const isCI = process.env.CI === "true";
const LOCAL_TEST_TIMEOUT_MS = 5_000;
const CI_TEST_TIMEOUT_MS = 20_000;
const CI_MAX_WORKERS = 2;

export default defineConfig({
  plugins: [react()],
  resolve: {
    tsconfigPaths: true,
    alias: {
      // `server-only` throws outside the react-server condition; unit tests run in Node.
      "server-only": fileURLToPath(new URL("./tests/stubs/server-only.ts", import.meta.url)),
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    include: ["**/*.test.{ts,tsx}"],
    exclude: ["node_modules/**", ".next/**", "e2e/**"],
    testTimeout: isCI ? CI_TEST_TIMEOUT_MS : LOCAL_TEST_TIMEOUT_MS,
    ...(isCI ? { maxWorkers: CI_MAX_WORKERS } : {}),
    // Spec 002 design §7: reports for Jenkins. Playwright's E2E output lives under
    // test-results/junit/ and test-results/artifacts/, so these paths don't clash.
    reporters: ["default", "junit"],
    outputFile: { junit: "test-results/junit.xml" },
    coverage: { provider: "v8", reporter: ["text", "cobertura"], reportsDirectory: "coverage" },
  },
});
