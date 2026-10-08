import { describe, expect, it, vi } from "vitest";

import { authFetch } from "@cronobit/shared";

describe("authFetch", () => {
  it("adds the bearer token", async () => {
    const base = vi.fn(async (_request: Request) => new Response("{}", { status: 200 }));
    const fetchWithAuth = authFetch(async () => "abc", base as unknown as typeof fetch);

    await fetchWithAuth("http://server/api/v1/me");

    expect(base.mock.calls[0]![0].headers.get("Authorization")).toBe("Bearer abc");
  });

  it("refreshes once on 401 and retries with the new token", async () => {
    const getToken = vi.fn(async (force: boolean) => (force ? "fresh" : "stale"));
    const base = vi.fn(async (request: Request) =>
      request.headers.get("Authorization") === "Bearer fresh"
        ? new Response("{}", { status: 200 })
        : new Response("{}", { status: 401 }),
    );
    const fetchWithAuth = authFetch(getToken, base as unknown as typeof fetch);

    const response = await fetchWithAuth("http://server/api/v1/me", { method: "GET" });

    expect(response.status).toBe(200);
    expect(getToken).toHaveBeenCalledWith(true);
    expect(base).toHaveBeenCalledTimes(2);
  });
});
