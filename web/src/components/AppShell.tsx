import { Link, Navigate, Outlet, useRouterState } from "@tanstack/react-router";
import { Menu, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useSession } from "../lib/session";
import { HeaderTimer } from "./HeaderTimer";

const LINKS = [
  ["/semana", "nav.week"],
  ["/reportes", "nav.reports"],
  ["/jira", "nav.jira"],
  ["/equipo", "nav.team"],
  ["/ajustes", "nav.settings"],
] as const;

/** Signed-in layout: top bar with the timer, side navigation, content up to 1200px. */
export function AppShell() {
  const { t } = useTranslation();
  const { state, logout } = useSession();
  const [open, setOpen] = useState(false);
  const pathname = useRouterState({ select: (s) => s.location.pathname });

  if (state.status === "loading") {
    return <div className="min-h-screen bg-bg" aria-busy="true" />;
  }
  if (state.status === "anonymous") {
    // While the redirect is in flight this layout renders once more on /login: keep the first target.
    if (pathname === "/login") return null;
    return <Navigate to="/login" search={{ next: pathname }} replace />;
  }

  const nav = (
    <nav aria-label={t("nav.menu")} className="flex flex-col gap-0.5">
      {LINKS.map(([to, label]) => (
        <Link
          key={to}
          to={to}
          onClick={() => setOpen(false)}
          className="rounded-md px-3 py-2 text-sm text-text-muted hover:bg-surface-2 hover:text-text"
          activeProps={{
            className: "bg-accent-soft font-medium text-text",
            "aria-current": "page",
          }}
        >
          {t(label)}
        </Link>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen bg-bg text-text">
      <header className="sticky top-0 z-30 border-b border-border bg-surface">
        <div className="mx-auto flex h-16 max-w-[1200px] items-center gap-4 px-4 md:px-6">
          <button
            type="button"
            className="rounded-md p-1.5 text-text-muted hover:bg-surface-2 md:hidden"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-label={t("nav.menu")}
          >
            {open ? <X aria-hidden className="size-5" /> : <Menu aria-hidden className="size-5" />}
          </button>
          <Link to="/semana" className="flex shrink-0 items-center gap-2">
            <img src="/icon-32.png" alt="" className="size-6" />
            <span className="hidden text-[15px] font-semibold tracking-[-0.01em] sm:inline">
              {t("app.name")}
            </span>
          </Link>
          <HeaderTimer />
        </div>
      </header>
      <div className="mx-auto flex max-w-[1200px] gap-8 px-4 py-6 md:px-6">
        <aside className={`${open ? "block" : "hidden"} w-full shrink-0 md:block md:w-48`}>
          {nav}
          <div className="mt-6 border-t border-border pt-4 text-[13px]">
            <p className="truncate font-medium">{state.me.name}</p>
            <p className="truncate text-text-muted">{state.me.memberships[0]?.org_name}</p>
            <button
              type="button"
              onClick={() => void logout()}
              className="mt-2 text-text-muted hover:text-text"
            >
              {t("nav.logout")}
            </button>
          </div>
        </aside>
        <main className={`${open ? "hidden" : "block"} min-w-0 flex-1 md:block`}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
