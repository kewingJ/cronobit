import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TimerReadout } from "./TimerReadout";

const labels = { running: "En curso", idle: "Sin timer" };

describe("TimerReadout", () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.setSystemTime(new Date("2026-10-06T10:00:30Z"));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("derives the live duration from startedAt", () => {
    render(
      <TimerReadout
        startedAt="2026-10-06T10:00:00Z"
        labels={labels}
        task="PAY-482 · Validar webhook"
        meta="Pagos"
      />,
    );

    expect(screen.getByText("En curso")).toBeInTheDocument();
    expect(screen.getByText("PAY-482 · Validar webhook")).toBeInTheDocument();
    expect(screen.getByText("0:00:30")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(5000);
    });

    expect(screen.getByText("0:00:35")).toBeInTheDocument();
  });

  it("shows zero and the idle label without a running entry", () => {
    render(<TimerReadout startedAt={null} labels={labels} task="ignored" />);

    expect(screen.getByText("Sin timer")).toBeInTheDocument();
    expect(screen.getByText("0:00:00")).toBeInTheDocument();
    expect(screen.queryByText("ignored")).not.toBeInTheDocument();
  });
});
