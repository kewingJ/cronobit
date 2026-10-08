/**
 * API client for the web app. The access token lives only in memory; the refresh token is an
 * httpOnly cookie the browser sends to /api/v1/auth/web (same origin through Caddy or Vite).
 */
import { ApiError, authFetch, createApiClient, unwrap } from "@cronobit/shared";

import i18n from "../i18n";

let accessToken: string | null = null;
let expiresAt = 0;
let refreshing: Promise<string | null> | null = null;

const EXPIRY_MARGIN_MS = 30_000;

export function setSession(session: { access_token: string; expires_in: number } | null): void {
  accessToken = session?.access_token ?? null;
  expiresAt = session ? Date.now() + session.expires_in * 1000 : 0;
}

/** Restores or renews the session from the cookie. Concurrent callers share one request. */
export function refreshSession(): Promise<string | null> {
  refreshing ??= (async () => {
    const response = await fetch("/api/v1/auth/web/refresh", {
      method: "POST",
      credentials: "same-origin",
    });
    if (!response.ok) {
      setSession(null);
      return null;
    }
    const session = (await response.json()) as { access_token: string; expires_in: number };
    setSession(session);
    return session.access_token;
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function token(force: boolean): Promise<string | null> {
  if (!force && accessToken && expiresAt - EXPIRY_MARGIN_MS > Date.now()) return accessToken;
  return refreshSession();
}

export const api = createApiClient(window.location.origin, { fetch: authFetch(token) });

/** Plain client for unauthenticated calls (login, invitation preview). */
export const publicApi = createApiClient(window.location.origin);

export async function login(email: string, password: string): Promise<void> {
  setSession(
    unwrap(
      await publicApi.POST("/api/v1/auth/web/login", {
        body: { email, password },
        credentials: "same-origin",
      }),
    ),
  );
}

export async function logout(): Promise<void> {
  await fetch("/api/v1/auth/web/logout", { method: "POST", credentials: "same-origin" }).catch(
    () => undefined,
  );
  setSession(null);
}

/** Downloads a file from the API with the session token (e.g. the CSV export). */
export async function download(path: string, filename: string): Promise<void> {
  const response = await authFetch(token)(path);
  if (!response.ok) throw new ApiError(response.status, "download_failed", response.statusText);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/**
 * A message for the person, in their language: by the server's reason, then by error code.
 * The server's own message is English and meant for logs, so it is never shown.
 */
export function errorMessage(exc: unknown, fallback: string): string {
  if (!(exc instanceof ApiError)) return fallback;
  for (const key of [exc.reason && `errors.${exc.reason}`, `errors.${exc.code}`]) {
    if (key && i18n.exists(key)) return i18n.t(key);
  }
  return fallback;
}
