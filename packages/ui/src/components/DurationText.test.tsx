import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DurationText } from "./DurationText";

describe("DurationText", () => {
  it("renders tabular h:mm:ss with a machine-readable duration", () => {
    render(<DurationText seconds={3725} data-testid="d" />);

    const element = screen.getByTestId("d");
    expect(element).toHaveTextContent("1:02:05");
    expect(element).toHaveAttribute("dateTime", "PT3725S");
    expect(element).toHaveAttribute("aria-live", "off");
    expect(element).toHaveClass("tabular-nums");
  });
});
