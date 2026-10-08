import { type ApiClient, authFetch, createApiClient, type TokenGetter } from "@cronobit/shared";

import { serverUrlItem } from "./storage";

export type { TokenGetter };

export class NotConfiguredError extends Error {
  constructor() {
    super("No server configured");
  }
}

export async function apiClient(getToken: TokenGetter): Promise<ApiClient> {
  const serverUrl = await serverUrlItem.getValue();
  if (!serverUrl) throw new NotConfiguredError();
  return createApiClient(serverUrl, { fetch: authFetch(getToken) });
}
