import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterAll, afterEach, beforeAll } from "vitest";

import { mswServer } from "./msw/server";

// Unhandled requests fail the test: every network call in a test must be mocked explicitly.
// (MSW 3 renamed `onUnhandledRequest` to `onUnhandledFrame`.)
beforeAll(() => mswServer.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  mswServer.resetHandlers();
  cleanup();
});
afterAll(() => mswServer.close());
