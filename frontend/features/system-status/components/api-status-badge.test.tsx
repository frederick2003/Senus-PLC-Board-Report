import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ApiStatusBadge } from "@/features/system-status/components/api-status-badge";

describe("ApiStatusBadge", () => {
  it("shows API ready", () => {
    render(<ApiStatusBadge readiness="ready" />);

    expect(screen.getByRole("status")).toHaveTextContent("API: ready");
  });

  it("shows API unavailable", () => {
    render(<ApiStatusBadge readiness="unavailable" />);

    expect(screen.getByRole("status")).toHaveTextContent("API: unavailable");
  });
});
