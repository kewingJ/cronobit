import { describe, expect, it } from "vitest";

import { uuidv7 } from "./uuid";

describe("uuidv7", () => {
  it("has version 7 and the RFC variant", () => {
    const id = uuidv7();
    expect(id).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  });

  it("encodes the timestamp so ids sort by time", () => {
    const earlier = uuidv7(Date.parse("2026-10-06T10:00:00Z"));
    const later = uuidv7(Date.parse("2026-10-06T10:00:01Z"));
    expect(earlier < later).toBe(true);
    expect(parseInt(earlier.replace(/-/g, "").slice(0, 12), 16)).toBe(
      Date.parse("2026-10-06T10:00:00Z"),
    );
  });

  it("is unique", () => {
    const ids = new Set(Array.from({ length: 1000 }, () => uuidv7(0)));
    expect(ids.size).toBe(1000);
  });
});
