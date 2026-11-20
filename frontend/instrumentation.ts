/** Runs once when the Next.js server starts. */
export async function register(): Promise<void> {
  // Node-only checks live in a separate module so the Edge bundle never sees `process.exit`.
  if (process.env.NEXT_RUNTIME === "nodejs") {
    await import("./instrumentation-node");
  }
}
