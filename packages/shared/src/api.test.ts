import { describe, expect, it } from "vitest";

import { ApiError, normalizeServerUrl, unwrap } from "./api";

describe("normalizeServerUrl", () => {
  it.each([
    ["192.168.1.50", "http://192.168.1.50"],
    ["http://localhost:8080/", "http://localhost:8080"],
    ["  https://cronobit.example.com//  ", "https://cronobit.example.com"],
    ["https://example.com/cronobit/", "https://example.com/cronobit"],
  ])("%s → %s", (input, expected) => {
    expect(normalizeServerUrl(input)).toBe(expected);
  });

  it("rejects garbage", () => {
    expect(() => normalizeServerUrl("http://")).toThrow();
  });
});

describe("unwrap", () => {
  it("returns data on success", () => {
    expect(unwrap({ data: { ok: 1 }, response: new Response(null, { status: 200 }) })).toEqual({
      ok: 1,
    });
  });

  it("throws ApiError with the uniform error body", () => {
    const error = {
      error: { code: "conflict", message: "Ya existe", details: { reason: "last_owner" } },
    };
    try {
      unwrap({ error, response: new Response(null, { status: 409 }) });
      expect.unreachable();
    } catch (exc) {
      expect(exc).toBeInstanceOf(ApiError);
      expect((exc as ApiError).code).toBe("conflict");
      expect((exc as ApiError).permanent).toBe(true);
      expect((exc as ApiError).reason).toBe("last_owner");
    }
  });

  it("marks 429 and 401 as retryable", () => {
    expect(new ApiError(429, "too_many_requests", "").permanent).toBe(false);
    expect(new ApiError(401, "unauthorized", "").permanent).toBe(false);
    expect(new ApiError(401, "unauthorized", "").reason).toBeNull();
  });
});
