import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Self-contained server bundle for a small runtime Docker image (spec 001, T10).
  output: "standalone",
  // Next traces `typescript` into the standalone server because it can load a TS config, but
  // the standalone server inlines the config at build time, so the runtime never needs it.
  outputFileTracingExcludes: {
    "*": ["node_modules/typescript/**", "node_modules/.pnpm/typescript@*/**"],
  },
};

export default nextConfig;
