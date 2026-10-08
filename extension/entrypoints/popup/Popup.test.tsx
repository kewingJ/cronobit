import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { fakeBrowser } from "wxt/testing/fake-browser";

import i18n from "../../src/i18n";
import { currentEntryItem, profileItem, todayItem } from "../../src/lib/storage";
import { Popup } from "./Popup";

describe("Popup", () => {
  beforeEach(async () => {
    fakeBrowser.reset();
    await i18n.changeLanguage("es");
  });

  it("asks to connect a server when nobody is signed in", async () => {
    render(<Popup />);

    expect(await screen.findByText("Conecta tu servidor")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Conectar servidor" })).toBeInTheDocument();
  });

  it("shows the running timer and today's entries", async () => {
    await profileItem.setValue({
      userId: "u1",
      name: "Ana",
      email: "ana@example.com",
      orgId: "o1",
      orgName: "Equipo",
      timezone: "America/Managua",
    });
    const running = {
      id: "e1",
      user_id: "u1",
      project_id: null,
      task_id: null,
      description: "PAY-482 · Validar webhook",
      started_at: new Date(Date.now() - 65_000).toISOString(),
      ended_at: null,
      duration_seconds: 0,
      billable: false,
      source: "extension" as const,
      tag_ids: [],
      jira_sync_status: "none" as const,
      jira_last_error: null,
      client_updated_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    await currentEntryItem.setValue(running);
    await todayItem.setValue({ date: "2026-10-06", entries: [running] });

    render(<Popup />);

    expect(await screen.findByRole("button", { name: /Parar/ })).toBeInTheDocument();
    expect(screen.getAllByText("PAY-482 · Validar webhook").length).toBeGreaterThan(0);
    expect(screen.getByText("Abrir panel")).toBeInTheDocument();
  });
});
