import createClient, { type Middleware } from "openapi-fetch";

import type { components, paths } from "./api-types";

export type Schemas = components["schemas"];
export type TimeEntry = Schemas["TimeEntryOut"];
export type ApiErrorBody = { error: { code: string; message: string; details: unknown } };

export interface ApiClientOptions {
  /** Custom fetch (e.g. one that adds the bearer token and retries on 401). */
  fetch?: typeof globalThis.fetch;
  middleware?: Middleware[];
}

/** Typed client for the Cronobit API (`baseUrl` is the server, without `/api/v1`). */
export function createApiClient(baseUrl: string, options: ApiClientOptions = {}) {
  const client = createClient<paths>({
    baseUrl: baseUrl.replace(/\/+$/, ""),
    ...(options.fetch ? { fetch: options.fetch } : {}),
  });
  for (const item of options.middleware ?? []) client.use(item);
  return client;
}

export type ApiClient = ReturnType<typeof createApiClient>;

/** Error with the API's uniform `{error: {code, message}}` body. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: unknown = {},
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** Machine-readable cause sent by the server (`details.reason`), for translated messages. */
  get reason(): string | null {
    const details = this.details as { reason?: unknown } | null;
    return typeof details?.reason === "string" ? details.reason : null;
  }

  /** 4xx (except 401/408/429) means the request will never succeed as is. */
  get permanent(): boolean {
    return this.status >= 400 && this.status < 500 && ![401, 408, 429].includes(this.status);
  }
}

/** Unwraps an openapi-fetch result, throwing ApiError on failure. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || !result.response.ok) {
    const body = result.error as Partial<ApiErrorBody> | undefined;
    throw new ApiError(
      result.response.status,
      body?.error?.code ?? "http_error",
      body?.error?.message ?? result.response.statusText,
      body?.error?.details ?? {},
    );
  }
  return result.data as T;
}

/** Normalizes a server URL typed by a person: adds http:// when missing, drops slashes. */
export function normalizeServerUrl(input: string): string {
  let value = input.trim();
  if (!/^https?:\/\//i.test(value)) value = `http://${value}`;
  const url = new URL(value);
  return `${url.protocol}//${url.host}${url.pathname.replace(/\/+$/, "")}`;
}

/** Returns a valid access token; `force` asks for a fresh one after a 401. */
export type TokenGetter = (force: boolean) => Promise<string | null>;

/** Fetch that adds the bearer token and, on a 401, gets a fresh token once and retries. */
export function authFetch(getToken: TokenGetter, baseFetch: typeof fetch = fetch): typeof fetch {
  return async (input, init) => {
    const request = new Request(input, init);
    const attempt = async (force: boolean) => {
      const token = await getToken(force);
      const authed = request.clone();
      if (token) authed.headers.set("Authorization", `Bearer ${token}`);
      return baseFetch(authed);
    };
    const response = await attempt(false);
    return response.status === 401 ? attempt(true) : response;
  };
}
