import { describe, expect, it } from "vitest";

import { addDays, localDate, localTime, nowIso, weekStart, zonedToUtc } from "./dates";

describe("localDate", () => {
  it("uses the local day in America/Managua (UTC-6)", () => {
    expect(localDate("2026-10-07T03:00:00Z", "America/Managua")).toBe("2026-10-06");
  });

  it("handles DST in America/New_York", () => {
    expect(localDate("2026-03-08T04:30:00Z", "America/New_York")).toBe("2026-03-07");
    expect(localDate("2026-07-01T03:59:00Z", "America/New_York")).toBe("2026-06-30");
  });
});

describe("weekStart", () => {
  it.each([
    ["2026-10-06", "2026-10-05"],
    ["2026-10-05", "2026-10-05"],
    ["2026-10-11", "2026-10-05"],
    ["2026-01-01", "2025-12-29"],
  ])("%s → %s", (day, expected) => {
    expect(weekStart(day)).toBe(expected);
  });
});

describe("nowIso", () => {
  it("returns UTC with milliseconds", () => {
    expect(nowIso(Date.parse("2026-10-06T15:04:05Z"))).toBe("2026-10-06T15:04:05.000Z");
  });
});

describe("zonedToUtc", () => {
  it.each([
    ["2026-10-06", "09:30", "America/Managua", "2026-10-06T15:30:00.000Z"],
    ["2026-10-06", "00:00", "America/Managua", "2026-10-06T06:00:00.000Z"],
    // New York: EST before the 8 March 2026 change, EDT after it.
    ["2026-03-07", "12:00", "America/New_York", "2026-03-07T17:00:00.000Z"],
    ["2026-03-09", "12:00", "America/New_York", "2026-03-09T16:00:00.000Z"],
    ["2026-10-06", "23:45", "UTC", "2026-10-06T23:45:00.000Z"],
  ])("%s %s in %s → %s", (day, time, zone, expected) => {
    expect(zonedToUtc(day, time, zone).toISOString()).toBe(expected);
  });
});

describe("localTime / addDays", () => {
  it("formats local hours and adds calendar days", () => {
    expect(localTime("2026-10-06T15:30:00Z", "America/Managua")).toBe("09:30");
    expect(addDays("2026-10-31", 1)).toBe("2026-11-01");
    expect(addDays("2026-10-05", -7)).toBe("2026-09-28");
  });
});
