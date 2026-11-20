import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, getApiClient, toApiError, UNKNOWN_ERROR_CODE } from "@/lib/api/client";
import { mswServer } from "@/tests/msw/server";

// The config and client are cached per module, so every test in this file uses one base URL.
const TEST_API_BASE_URL = "http://api.test";
const HEALTH_URL = `${TEST_API_BASE_URL}/health`;

beforeEach(() => {
  vi.stubEnv("API_BASE_URL", TEST_API_BASE_URL);
});

describe("getApiClient", () => {
  it("returns typed data for a 200 response", async () => {
    mswServer.use(http.get(HEALTH_URL, () => HttpResponse.json({ status: "ok" })));

    const { data, error, response } = await getApiClient().GET("/health");

    expect(response.status).toBe(200);
    expect(error).toBeUndefined();
    expect(data?.status).toBe("ok");
  });
});

describe("toApiError", () => {
  it("parses backend error shape into ApiError", async () => {
    mswServer.use(
      http.get(HEALTH_URL, () =>
        HttpResponse.json(
          { code: "database_unavailable", detail: "Database is unreachable" },
          { status: 503 },
        ),
      ),
    );

    const { error, response } = await getApiClient().GET("/health");
    const apiError = toApiError(response, error);

    expect(apiError).toBeInstanceOf(ApiError);
    expect(apiError).toMatchObject({
      status: 503,
      code: "database_unavailable",
      detail: "Database is unreachable",
    });
  });

  it("falls back to an unknown error when the body is not the backend error shape", async () => {
    mswServer.use(
      http.get(HEALTH_URL, () => HttpResponse.text("<html>Bad gateway</html>", { status: 502 })),
    );

    const { error, response } = await getApiClient().GET("/health");
    const apiError = toApiError(response, error);

    expect(apiError).toMatchObject({
      status: 502,
      code: UNKNOWN_ERROR_CODE,
      detail: "Request failed with status 502",
    });
  });
});
