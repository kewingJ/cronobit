import { type Schemas } from "@cronobit/shared";
import { createContext, useContext } from "react";

export type Me = Schemas["MeOut"];

export type SessionState =
  { status: "loading" } | { status: "anonymous" } | { status: "signed-in"; me: Me };

export interface SessionValue {
  state: SessionState;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  reloadMe: () => Promise<void>;
}

export const SessionContext = createContext<SessionValue | null>(null);

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession outside SessionProvider");
  return value;
}

/** The signed-in person (only call inside the authenticated layout). */
export function useMe(): Me {
  const { state } = useSession();
  if (state.status !== "signed-in") throw new Error("useMe without a session");
  return state.me;
}

export function isAtLeast(me: Me, role: "manager" | "admin" | "owner"): boolean {
  const rank = { member: 0, manager: 1, admin: 2, owner: 3 } as const;
  const current = me.memberships[0]?.role ?? "member";
  return rank[current] >= rank[role];
}
