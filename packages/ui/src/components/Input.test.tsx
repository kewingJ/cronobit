import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Input } from "./Input";

describe("Input", () => {
  it("links the error message to the field", () => {
    render(<Input label="URL del servidor" error="No pudimos conectar" />);

    const input = screen.getByLabelText("URL del servidor");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAccessibleDescription("No pudimos conectar");
  });
});
