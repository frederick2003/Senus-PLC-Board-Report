import "server-only";

import createClient from "openapi-fetch";
import { z } from "zod";

import { getServerConfig } from "@/lib/config";

import type { paths } from "@/lib/api/schema";
import type { Client } from "openapi-fetch";

export const API_REQUEST_TIMEOUT_MS = 3000;
export const UNKNOWN_ERROR_CODE = "unknown_error";

// The backend's `ErrorOut` body. Parsed with Zod because error bodies are untrusted (a proxy
// can answer with HTML). Once T4 publishes `ErrorOut` in OpenAPI, add
// `satisfies z.ZodType<components["schemas"]["ErrorOut"]>` so this stays tied to the
// generated type.
const errorBodySchema = z.object({
  code: z.string(),
  detail: z.string(),
});

/** A non-2xx backend response, carrying the backend's `{code, detail}` error shape. */
export class ApiError extends Error {
  override name = "ApiError";
  readonly status: number;
  readonly code: string;
  readonly detail: string;

  constructor(status: number, code: string, detail: string) {
    super(`API request failed with status ${status} (${code}): ${detail}`);
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

/**
 * Turns a failed response and its parsed body (openapi-fetch's `error`) into an `ApiError`.
 * Falls back to `UNKNOWN_ERROR_CODE` when the body is not the backend's `{code, detail}`.
 */
export function toApiError(response: Response, errorBody: unknown): ApiError {
  const parsedBody = errorBodySchema.safeParse(errorBody);
  if (parsedBody.success) {
    return new ApiError(response.status, parsedBody.data.code, parsedBody.data.detail);
  }

  return new ApiError(
    response.status,
    UNKNOWN_ERROR_CODE,
    `Request failed with status ${response.status}`,
  );
}

// A fresh timeout per request: a signal passed in the client options would be created once
// and expire for every later request.
function fetchWithTimeout(request: Request): Promise<Response> {
  const timeoutSignal = AbortSignal.timeout(API_REQUEST_TIMEOUT_MS);
  return fetch(request, { signal: AbortSignal.any([request.signal, timeoutSignal]) });
}

let cachedApiClient: Client<paths> | undefined;

/**
 * The typed backend client. Created on first use (not at module load) so `next build` does
 * not need `API_BASE_URL`. `cache: "no-store"` keeps Next.js from caching backend reads.
 */
export function getApiClient(): Client<paths> {
  cachedApiClient ??= createClient<paths>({
    baseUrl: getServerConfig().API_BASE_URL,
    cache: "no-store",
    fetch: fetchWithTimeout,
  });
  return cachedApiClient;
}
