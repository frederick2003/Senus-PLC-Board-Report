// @vitest-environment node
// Server-only code: run it with Node's own fetch, AbortSignal and DOMException, as Next does.
import { delay, http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { fetchApiReadiness } from "@/features/system-status/api/fetch-api-readiness";
import { mswServer } from "@/tests/msw/server";

// The config and client are cached per module, so every test in this file uses one base URL.
const TEST_API_BASE_URL = "http://api.test";
const READY_URL = `${TEST_API_BASE_URL}/health/ready`;
const SHORT_TIMEOUT_MS = 20;

beforeEach(() => {
  vi.stubEnv("API_BASE_URL", TEST_API_BASE_URL);
  // The failure paths log a warning by design; keep the test output clean.
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
});

describe("fetchApiReadiness", () => {
  it("returns ready on 200", async () => {
    mswServer.use(http.get(READY_URL, () => HttpResponse.json({ status: "ready" })));

    await expect(fetchApiReadiness()).resolves.toBe("ready");
  });

  it("returns unavailable on 503", async () => {
    mswServer.use(
      http.get(READY_URL, () =>
        HttpResponse.json(
          { code: "database_unavailable", detail: "Database did not answer within 2.0s" },
          { status: 503 },
        ),
      ),
    );

    await expect(fetchApiReadiness()).resolves.toBe("unavailable");
    expect(console.warn).toHaveBeenCalledWith(expect.stringContaining("database_unavailable"));
  });

  it("returns unavailable on an unexpected non-2xx response", async () => {
    mswServer.use(
      http.get(READY_URL, () => HttpResponse.text("<html>Bad gateway</html>", { status: 502 })),
    );

    await expect(fetchApiReadiness()).resolves.toBe("unavailable");
  });

  it("returns unavailable on network error", async () => {
    mswServer.use(http.get(READY_URL, () => HttpResponse.error()));

    await expect(fetchApiReadiness()).resolves.toBe("unavailable");
  });

  it("returns unavailable when the request times out", async () => {
    // Shorten the client's real 3 s timeout so the real abort path runs without slowing the suite.
    const createTimeoutSignal = AbortSignal.timeout.bind(AbortSignal);
    vi.spyOn(AbortSignal, "timeout").mockImplementation(() =>
      createTimeoutSignal(SHORT_TIMEOUT_MS),
    );
    mswServer.use(
      http.get(READY_URL, async () => {
        await delay("infinite");
        return HttpResponse.json({ status: "ready" });
      }),
    );

    await expect(fetchApiReadiness()).resolves.toBe("unavailable");
    expect(console.warn).toHaveBeenCalledWith(expect.stringContaining("TimeoutError"));
  });
});
