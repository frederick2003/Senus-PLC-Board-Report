import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import HomeError from "@/app/error";

describe("HomeError", () => {
  it("retries the page when the user clicks try again", async () => {
    const reset = vi.fn();
    const user = userEvent.setup();
    render(<HomeError error={new Error("boom")} reset={reset} />);

    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(reset).toHaveBeenCalledOnce();
  });
});
