import { describe, expect, it } from "vitest";

import { elapsedSeconds, formatBadgeDuration, formatDuration } from "./duration";

describe("elapsedSeconds", () => {
  it("computes seconds from the stored start, not from memory", () => {
    const now = Date.parse("2026-10-06T10:01:05.900Z");
    expect(elapsedSeconds("2026-10-06T10:00:00.000Z", now)).toBe(65);
  });

  it("never returns negative values when clocks drift", () => {
    const now = Date.parse("2026-10-06T09:59:58Z");
    expect(elapsedSeconds("2026-10-06T10:00:00Z", now)).toBe(0);
  });

  it("rejects invalid dates", () => {
    expect(() => elapsedSeconds("not-a-date")).toThrow(RangeError);
  });
});

describe("formatDuration", () => {
  it.each([
    [0, "0:00:00"],
    [309, "0:05:09"],
    [3600, "1:00:00"],
    [97200, "27:00:00"],
    [-5, "0:00:00"],
  ])("%i s → %s", (seconds, expected) => {
    expect(formatDuration(seconds)).toBe(expected);
  });
});

describe("formatBadgeDuration", () => {
  it.each([
    [25, "0m"],
    [420, "7m"],
    [3599, "59m"],
    [3600, "1:00"],
    [5100, "1:25"],
    [36000, "10h"],
    [400000, "99h+"],
  ])("%i s → %s", (seconds, expected) => {
    expect(formatBadgeDuration(seconds)).toBe(expected);
  });
});
