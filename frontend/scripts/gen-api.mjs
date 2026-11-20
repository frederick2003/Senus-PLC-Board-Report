// Generates lib/api/schema.d.ts from the backend's OpenAPI schema (spec 001 design §4.2).
// A node script rather than `${API_BASE_URL:-...}` in package.json, because pnpm runs
// scripts through cmd.exe on Windows, where shell parameter defaults don't work.
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";

const DEFAULT_API_BASE_URL = "http://localhost:8000";
const OUTPUT_PATH = "lib/api/schema.d.ts";

const apiBaseUrl = (process.env.API_BASE_URL || DEFAULT_API_BASE_URL).replace(/\/+$/, "");
const schemaUrl = `${apiBaseUrl}/openapi.json`;

// Resolve the CLI through its package.json (the package `exports` hide `bin/`).
const require = createRequire(import.meta.url);
const packageDirectory = dirname(require.resolve("openapi-typescript/package.json"));
const cliPath = join(packageDirectory, "bin", "cli.js");

const result = spawnSync(process.execPath, [cliPath, schemaUrl, "-o", OUTPUT_PATH], {
  stdio: "inherit",
});
process.exit(result.status ?? 1);
