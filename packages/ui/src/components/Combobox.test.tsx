import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Combobox } from "./Combobox";

const options = [
  { id: "1", label: "Revisar PR", meta: "Pagos" },
  { id: "2", label: "Daily", meta: "Equipo" },
];

describe("Combobox", () => {
  it("searches and picks an option with the keyboard", async () => {
    const onChange = vi.fn();
    const onQueryChange = vi.fn();
    render(
      <Combobox
        label="Tarea"
        value={null}
        options={options}
        onChange={onChange}
        onQueryChange={onQueryChange}
        emptyText="Sin resultados"
        clearText="Quitar"
      />,
    );

    await userEvent.type(screen.getByRole("combobox", { name: "Tarea" }), "re");
    await userEvent.keyboard("{ArrowDown}{ArrowDown}{Enter}");

    expect(onQueryChange).toHaveBeenLastCalledWith("re");
    expect(onChange).toHaveBeenCalledWith(options[1]);
  });

  it("lets Enter submit the form when no option is highlighted", async () => {
    const onChange = vi.fn();
    const onSubmit = vi.fn((event: Event) => event.preventDefault());
    render(
      <form onSubmit={(event) => onSubmit(event.nativeEvent)}>
        <Combobox
          label="Tarea"
          value={null}
          options={options}
          onChange={onChange}
          onQueryChange={() => {}}
          emptyText="Sin resultados"
          clearText="Quitar"
        />
      </form>,
    );

    await userEvent.type(screen.getByRole("combobox"), "Pasarela de pago{Enter}");

    expect(onChange).not.toHaveBeenCalled();
    expect(onSubmit).toHaveBeenCalledOnce();
  });

  it("explains when nothing matches", async () => {
    render(
      <Combobox
        label="Tarea"
        value={null}
        options={[]}
        onChange={() => {}}
        onQueryChange={() => {}}
        emptyText="Sin resultados"
        clearText="Quitar"
      />,
    );

    await userEvent.click(screen.getByRole("combobox"));

    expect(screen.getByText("Sin resultados")).toBeInTheDocument();
  });
});
