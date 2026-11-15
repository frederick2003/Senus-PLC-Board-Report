import "server-only";

import { z } from "zod";

const serverConfigSchema = z.object({
  API_BASE_URL: z.url({ protocol: /^https?$/ }),
});

export type ServerConfig = z.infer<typeof serverConfigSchema>;

type EnvironmentVariables = Record<string, string | undefined>;

export class ConfigError extends Error {
  override name = "ConfigError";
}

export function parseServerConfig(env: EnvironmentVariables): ServerConfig {
  const parsed = serverConfigSchema.safeParse(env);
  if (parsed.success) {
    return parsed.data;
  }

  const invalidVariables = parsed.error.issues.map((issue) => issue.path.join("."));
  throw new ConfigError(`Invalid or missing environment variables: ${invalidVariables.join(", ")}`);
}

let cachedServerConfig: ServerConfig | undefined;

/**
 * Validated server config. Parsed lazily (not at module load) so `next build` does not
 * need runtime env; `instrumentation.ts` calls this on server start so a bad env still
 * fails fast.
 */
export function getServerConfig(): ServerConfig {
  cachedServerConfig ??= parseServerConfig(process.env);
  return cachedServerConfig;
}
