import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { TimerButton } from "./TimerButton";

const labels = { start: "Iniciar", stop: "Parar", syncing: "Sincronizando" };

describe("TimerButton", () => {
  it("starts the timer when idle", async () => {
    const onClick = vi.fn();
    render(<TimerButton state="idle" labels={labels} onClick={onClick} />);

    const button = screen.getByRole("button", { name: "Iniciar" });
    await userEvent.click(button);

    expect(button).toHaveAttribute("aria-pressed", "false");
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("offers stop while running", () => {
    render(<TimerButton state="running" labels={labels} onClick={() => {}} />);

    expect(screen.getByRole("button", { name: "Parar" })).toHaveAttribute("aria-pressed", "true");
  });

  it("is disabled while syncing", () => {
    render(<TimerButton state="syncing" labels={labels} onClick={() => {}} />);

    expect(screen.getByRole("button", { name: "Sincronizando" })).toBeDisabled();
  });
});
