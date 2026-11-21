import "server-only";

import { getApiClient, toApiError } from "@/lib/api/client";

import type { ApiReadiness } from "@/features/system-status/types";

// fetch rejects with a TypeError when the connection fails, and the client's
// `AbortSignal.timeout` rejects with a DOMException named "TimeoutError".
function isNetworkOrTimeoutError(error: unknown): error is Error {
  const isTimeout = error instanceof DOMException && error.name === "TimeoutError";
  return error instanceof TypeError || isTimeout;
}

/**
 * Asks the backend whether it can serve traffic (`GET /health/ready`). An unreachable,
 * slow or unhealthy backend is an expected state, so it returns `"unavailable"` rather than
 * throwing; anything else (e.g. invalid config) still throws to the route's `error.tsx`.
 */
export async function fetchApiReadiness(): Promise<ApiReadiness> {
  try {
    const { error, response } = await getApiClient().GET("/health/ready");
    if (response.ok) {
      return "ready";
    }

    console.warn(`API readiness check failed: ${toApiError(response, error).message}`);
    return "unavailable";
  } catch (error) {
    if (!isNetworkOrTimeoutError(error)) {
      throw error;
    }

    console.warn(`API readiness check failed: ${error.name}: ${error.message}`);
    return "unavailable";
  }
}
