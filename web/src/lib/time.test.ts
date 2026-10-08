import { describe, expect, it } from "vitest";

import { bounds, monthOf, weekOf } from "./time";

describe("time helpers", () => {
  it("weeks start on Monday", () => {
    expect(weekOf("2026-10-07")).toEqual({ first: "2026-10-05", last: "2026-10-11" });
    expect(weekOf("2026-10-11")).toEqual({ first: "2026-10-05", last: "2026-10-11" });
  });

  it("months handle year boundaries and offsets", () => {
    expect(monthOf("2026-10-07")).toEqual({ first: "2026-10-01", last: "2026-10-31" });
    expect(monthOf("2026-01-15", -1)).toEqual({ first: "2025-12-01", last: "2025-12-31" });
    expect(monthOf("2028-03-01", -1)).toEqual({ first: "2028-02-01", last: "2028-02-29" });
  });

  it("bounds are the local midnights in UTC", () => {
    expect(bounds("2026-10-05", "2026-10-11", "America/Managua")).toEqual({
      from: "2026-10-05T06:00:00.000Z",
      to: "2026-10-12T06:00:00.000Z",
    });
  });

  it("bounds follow daylight saving changes", () => {
    // New York leaves DST on 2026-11-01: that day lasts 25 hours.
    expect(bounds("2026-11-01", "2026-11-01", "America/New_York")).toEqual({
      from: "2026-11-01T04:00:00.000Z",
      to: "2026-11-02T05:00:00.000Z",
    });
  });
});
