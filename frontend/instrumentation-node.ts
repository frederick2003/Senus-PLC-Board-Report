import { getServerConfig } from "@/lib/config";

const INVALID_CONFIG_EXIT_CODE = 1;

// Next.js only logs errors thrown from `register()` and keeps serving, which would leave a
// broken server running. Exit explicitly so the container fails fast and restarts visibly.
try {
  getServerConfig();
} catch (configError) {
  console.error(configError);
  process.exit(INVALID_CONFIG_EXIT_CODE);
}
