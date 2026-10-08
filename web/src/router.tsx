import {
  createRootRoute,
  createRoute,
  createRouter,
  Navigate,
  Outlet,
} from "@tanstack/react-router";

import { AppShell } from "./components/AppShell";
import { NotFound } from "./components/NotFound";
import { InvitePage } from "./routes/InvitePage";
import { JiraPage } from "./routes/JiraPage";
import { LoginPage } from "./routes/LoginPage";
import { ReportsPage } from "./routes/ReportsPage";
import { SettingsPage } from "./routes/SettingsPage";
import { TeamPage } from "./routes/TeamPage";
import { WeekPage } from "./routes/WeekPage";

const rootRoute = createRootRoute({ component: Outlet, notFoundComponent: NotFound });

const loginRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/login",
  validateSearch: (search: Record<string, unknown>): { next?: string } =>
    typeof search.next === "string" && /^\/(?!\/|login)/.test(search.next)
      ? { next: search.next }
      : {},
  component: LoginPage,
});

const inviteRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/invite/$token",
  component: InvitePage,
});

const appRoute = createRoute({ getParentRoute: () => rootRoute, id: "app", component: AppShell });

const indexRoute = createRoute({
  getParentRoute: () => appRoute,
  path: "/",
  component: () => <Navigate to="/semana" replace />,
});

const weekRoute = createRoute({
  getParentRoute: () => appRoute,
  path: "/semana",
  component: WeekPage,
});
const reportsRoute = createRoute({
  getParentRoute: () => appRoute,
  path: "/reportes",
  component: ReportsPage,
});
const jiraRoute = createRoute({
  getParentRoute: () => appRoute,
  path: "/jira",
  component: JiraPage,
});
const teamRoute = createRoute({
  getParentRoute: () => appRoute,
  path: "/equipo",
  component: TeamPage,
});
const settingsRoute = createRoute({
  getParentRoute: () => appRoute,
  path: "/ajustes",
  component: SettingsPage,
});

export const router = createRouter({
  routeTree: rootRoute.addChildren([
    loginRoute,
    inviteRoute,
    appRoute.addChildren([
      indexRoute,
      weekRoute,
      reportsRoute,
      jiraRoute,
      teamRoute,
      settingsRoute,
    ]),
  ]),
});

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
