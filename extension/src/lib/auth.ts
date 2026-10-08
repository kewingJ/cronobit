import { ApiError, createApiClient, unwrap } from "@cronobit/shared";

import {
  accessTokenItem,
  clearSession,
  profileItem,
  refreshTokenItem,
  serverUrlItem,
  syncStateItem,
} from "./storage";

/** Seconds of margin so a token is not used right as it expires. */
const EXPIRY_MARGIN_MS = 30_000;

interface TokenPair {
  access_token: string;
  refresh_token: string;
  expires_in: number;
}

async function storeTokens(tokens: TokenPair): Promise<void> {
  await Promise.all([
    refreshTokenItem.setValue(tokens.refresh_token),
    accessTokenItem.setValue({
      token: tokens.access_token,
      expiresAt: Date.now() + tokens.expires_in * 1000,
    }),
  ]);
}

/** Signs in and stores tokens + profile. Runs in the onboarding page. */
export async function login(serverUrl: string, email: string, password: string): Promise<void> {
  const client = createApiClient(serverUrl);
  const tokens = unwrap(await client.POST("/api/v1/auth/login", { body: { email, password } }));
  await serverUrlItem.setValue(serverUrl);
  await storeTokens(tokens);
  await loadProfile(serverUrl, tokens.access_token);
}

export async function loadProfile(serverUrl: string, accessToken: string): Promise<void> {
  const client = createApiClient(serverUrl);
  const me = unwrap(
    await client.GET("/api/v1/me", { headers: { Authorization: `Bearer ${accessToken}` } }),
  );
  const membership = me.memberships[0] ?? null;
  await profileItem.setValue({
    userId: me.id,
    name: me.name,
    email: me.email,
    orgId: membership?.org_id ?? null,
    orgName: membership?.org_name ?? null,
    timezone: me.timezone,
  });
}

let refreshing: Promise<string | null> | null = null;

/**
 * Rotates the refresh token. Only the background calls this: refresh tokens are single use,
 * so two contexts refreshing at once would trip reuse detection and end the session.
 * Concurrent callers share one request.
 */
export function refreshAccessToken(): Promise<string | null> {
  refreshing ??= doRefresh().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function doRefresh(): Promise<string | null> {
  const [serverUrl, refreshToken] = await Promise.all([
    serverUrlItem.getValue(),
    refreshTokenItem.getValue(),
  ]);
  if (!serverUrl || !refreshToken) return null;
  try {
    const tokens = unwrap(
      await createApiClient(serverUrl).POST("/api/v1/auth/refresh", {
        body: { refresh_token: refreshToken },
      }),
    );
    await storeTokens(tokens);
    return tokens.access_token;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      // Revoked or expired: the person has to sign in again.
      await clearSession();
      await syncStateItem.setValue({
        online: true,
        failures: 0,
        retryAt: null,
        lastSyncAt: null,
        lastError: "session_expired",
      });
      return null;
    }
    throw error;
  }
}

/** Valid access token for the background, refreshing it when needed. */
export async function backgroundAccessToken(force = false): Promise<string | null> {
  const stored = await accessTokenItem.getValue();
  if (!force && stored && stored.expiresAt - EXPIRY_MARGIN_MS > Date.now()) return stored.token;
  return refreshAccessToken();
}

export async function logout(): Promise<void> {
  const [serverUrl, refreshToken] = await Promise.all([
    serverUrlItem.getValue(),
    refreshTokenItem.getValue(),
  ]);
  if (serverUrl && refreshToken) {
    // Best effort: the local session is cleared even if the server cannot be reached.
    await createApiClient(serverUrl)
      .POST("/api/v1/auth/logout", { body: { refresh_token: refreshToken } })
      .catch(() => undefined);
  }
  await clearSession();
}
