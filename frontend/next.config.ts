import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Self-contained server bundle for a small runtime Docker image (spec 001, T10).
  output: "standalone",
};

export default nextConfig;
