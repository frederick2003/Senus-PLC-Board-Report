import { describe, expect, it } from "vitest";

import { ConfigError, parseServerConfig } from "@/lib/config";

describe("parseServerConfig", () => {
  it("config throws listing missing API_BASE_URL", () => {
    expect(() => parseServerConfig({})).toThrowError(ConfigError);
    expect(() => parseServerConfig({})).toThrowError(/API_BASE_URL/);
  });

  it("rejects an API_BASE_URL that is not http or https", () => {
    expect(() => parseServerConfig({ API_BASE_URL: "ftp://api:8000" })).toThrowError(
      /API_BASE_URL/,
    );
  });

  it("returns the parsed config when the environment is valid", () => {
    const serverConfig = parseServerConfig({ API_BASE_URL: "http://api:8000" });

    expect(serverConfig).toEqual({ API_BASE_URL: "http://api:8000" });
  });
});
