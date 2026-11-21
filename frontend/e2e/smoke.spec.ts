import { expect, test } from "@playwright/test";

// spec 001 AC-13, AC-19: the landing page, served by the compose stack, reports the API as ready.
test("landing page shows API ready", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Senus PLC Board Report" })).toBeVisible();
  // loading.tsx renders a skeleton that is also role="status", so wait for the text itself.
  await expect(page.getByRole("status")).toHaveText(/API: ready/);
});
