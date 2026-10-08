import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SyncBadge } from "./Badge";

const labels = {
  none: "Sin Jira",
  pending: "Pendiente de enviar",
  queued: "Enviando…",
  synced: "Enviado a Jira",
  error: "Error al enviar",
  skipped: "Omitido",
};

describe("SyncBadge", () => {
  it.each(["pending", "synced", "error"] as const)(
    "pairs the %s color with an icon and text",
    (status) => {
      const { container } = render(<SyncBadge status={status} labels={labels} />);

      expect(screen.getByText(labels[status])).toBeInTheDocument();
      expect(container.querySelector("svg")).not.toBeNull();
      expect(container.firstChild).toHaveAttribute("data-status", status);
    },
  );
});
