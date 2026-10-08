import { describe, expect, it } from "vitest";

import type { TimeEntry } from "./api";
import { groupByDay, isSendable } from "./review";

function entry(
  id: string,
  startedAt: string,
  seconds: number,
  status: TimeEntry["jira_sync_status"],
): TimeEntry {
  return {
    id,
    user_id: "u",
    project_id: null,
    task_id: "t",
    task: null,
    project: null,
    description: "",
    started_at: startedAt,
    ended_at: startedAt,
    duration_seconds: seconds,
    billable: false,
    source: "extension",
    tag_ids: [],
    jira_sync_status: status,
    jira_last_error: null,
    client_updated_at: startedAt,
    updated_at: startedAt,
  };
}

describe("groupByDay", () => {
  it("groups by the local day in the person's time zone", () => {
    const days = groupByDay(
      [
        entry("late", "2026-10-07T03:00:00Z", 1800, "pending"), // 21:00 on the 6th in Managua
        entry("day", "2026-10-06T15:00:00Z", 600, "pending"),
        entry("next", "2026-10-07T15:00:00Z", 60, "pending"),
      ],
      "America/Managua",
    );

    expect(days.map((day) => [day.date, day.entries.map((e) => e.id), day.seconds])).toEqual([
      ["2026-10-07", ["next"], 60],
      ["2026-10-06", ["late", "day"], 2400],
    ]);
  });
});

describe("isSendable", () => {
  it.each([
    ["pending", 120, true],
    ["error", 120, true],
    ["pending", 59, false],
    ["queued", 120, false],
    ["skipped", 120, false],
  ] as const)("%s with %is → %s", (status, seconds, expected) => {
    expect(isSendable(entry("e", "2026-10-06T15:00:00Z", seconds, status))).toBe(expected);
  });
});
