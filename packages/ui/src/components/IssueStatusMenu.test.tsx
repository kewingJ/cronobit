import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { IssueStatusMenu } from "./IssueStatusMenu";

const labels = {
  change: "Cambiar estado",
  unknown: "Sin estado",
  loading: "Cargando…",
  none: "Sin otros estados",
  unreachable: "Sin conexión",
};

describe("IssueStatusMenu", () => {
  it("lists the workflow's transitions and moves the issue", async () => {
    const onMove = vi.fn(async () => {});
    render(
      <IssueStatusMenu
        status="Tareas por hacer"
        labels={labels}
        loadTransitions={async () => [
          { id: "21", name: "Iniciar", to_status: "En curso" },
          { id: "31", name: "Finalizada", to_status: "Finalizada" },
        ]}
        onMove={onMove}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Cambiar estado" }));
    await userEvent.click(await screen.findByRole("menuitem", { name: /En curso/ }));

    expect(onMove).toHaveBeenCalledWith(expect.objectContaining({ id: "21" }));
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("shows Jira's error inside the menu", async () => {
    render(
      <IssueStatusMenu
        status="To Do"
        labels={labels}
        loadTransitions={async () => {
          throw new Error("Jira dijo que no");
        }}
        onMove={async () => {}}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Cambiar estado" }));

    expect(await screen.findByText("Jira dijo que no")).toBeInTheDocument();
  });
});
