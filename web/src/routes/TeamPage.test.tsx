import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeAll, describe, expect, it, vi } from "vitest";

import i18n from "../i18n";
import { type Me, SessionContext } from "../lib/session";
import { TeamPage } from "./TeamPage";

const members = [
  {
    id: "m1",
    user_id: "u1",
    name: "Ana Owner",
    email: "ana@example.com",
    role: "owner",
    active: true,
    joined_at: "2026-10-01T00:00:00Z",
  },
  {
    id: "m2",
    user_id: "u2",
    name: "Beto Member",
    email: "beto@example.com",
    role: "member",
    active: true,
    joined_at: "2026-10-02T00:00:00Z",
  },
];

vi.mock("../lib/api", () => ({
  api: {
    GET: vi.fn(async (path: string) => ({
      data: path === "/api/v1/members" ? members : [],
      response: new Response(),
    })),
  },
  errorMessage: (_: unknown, fallback: string) => fallback,
}));

function me(role: "owner" | "member", id: string): Me {
  return {
    id,
    email: "x@example.com",
    name: "X",
    timezone: "America/Managua",
    locale: "es",
    theme: "system",
    jira_auto_in_progress: false,
    memberships: [{ org_id: "o1", org_name: "Equipo", role }],
  };
}

function renderAs(person: Me, children: ReactNode) {
  const value = {
    state: { status: "signed-in" as const, me: person },
    login: vi.fn(),
    logout: vi.fn(),
    reloadMe: vi.fn(),
  };
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
    </QueryClientProvider>,
  );
}

describe("TeamPage", () => {
  beforeAll(async () => {
    await i18n.changeLanguage("es");
  });

  it("lets an owner change roles and invite", async () => {
    renderAs(me("owner", "u1"), <TeamPage />);

    expect(await screen.findByText("Beto Member")).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Rol de Beto Member" })).toHaveValue("member");
    expect(screen.getByRole("heading", { name: "Invitar a alguien" })).toBeInTheDocument();
  });

  it("is read-only for a member", async () => {
    renderAs(me("member", "u2"), <TeamPage />);

    expect(await screen.findByText("Ana Owner")).toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Invitar a alguien" })).not.toBeInTheDocument();
    expect(screen.getByText(/Solo administradores/)).toBeInTheDocument();
  });
});
