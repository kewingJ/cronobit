import type { Schemas } from "@cronobit/shared";
import { describe, expect, it } from "vitest";

import { mergeResults, retryDelayMs, toSyncOps } from "./queue";
import type { OutboxOp } from "./storage";
import { startTimer } from "./timer-state";

const params = { userId: "u1", description: "A", taskId: null, projectId: null };

function serverEntry(id: string, extra: Partial<Schemas["TimeEntryOut"]> = {}) {
  return {
    id,
    user_id: "u1",
    project_id: null,
    task_id: null,
    description: "A",
    started_at: "2026-10-06T10:00:00Z",
    ended_at: null,
    duration_seconds: 0,
    billable: false,
    source: "extension" as const,
    tag_ids: [],
    jira_sync_status: "none" as const,
    jira_last_error: null,
    client_updated_at: "2026-10-06T10:00:00Z",
    updated_at: "2026-10-06T10:00:01Z",
    ...extra,
  };
}

describe("retryDelayMs", () => {
  it.each([
    [1, 1],
    [2, 2],
    [3, 5],
    [4, 10],
    [9, 10],
  ])("after %i failures waits %i min", (failures, minutes) => {
    expect(retryDelayMs(failures)).toBe(minutes * 60_000);
  });
});

describe("toSyncOps", () => {
  it("maps to the API's snake_case", () => {
    const op: OutboxOp = {
      opId: "o1",
      op: "stop",
      entityId: "e1",
      payload: { ended_at: "x" },
      clientUpdatedAt: "t",
    };
    expect(toSyncOps([op])).toEqual([
      {
        op_id: "o1",
        op: "stop",
        entity_id: "e1",
        payload: { ended_at: "x" },
        client_updated_at: "t",
      },
    ]);
  });
});

describe("mergeResults", () => {
  it("replaces the local copy with the canonical entry", () => {
    const { state, ops } = startTimer(
      { current: null, today: [] },
      params,
      "2026-10-06T10:00:00Z",
      {
        entryId: "e1",
        opId: "o1",
      },
    );
    const canonical = serverEntry("e1");

    const merged = mergeResults(
      state,
      ops,
      {
        results: [{ op_id: "o1", status: "applied", entity: canonical, error: null }],
        current: canonical,
      },
      [],
    );

    expect(merged.current?.pending).toBe(false);
    expect(merged.today[0]?.updated_at).toBe("2026-10-06T10:00:01Z");
  });

  it("keeps rejected entries with a visible error", () => {
    const { state, ops } = startTimer(
      { current: null, today: [] },
      params,
      "2026-10-06T10:00:00Z",
      {
        entryId: "e1",
        opId: "o1",
      },
    );

    const merged = mergeResults(
      state,
      ops,
      {
        results: [
          {
            op_id: "o1",
            status: "error",
            entity: null,
            error: { code: "validation_failed", message: "Mal" },
          },
        ],
        current: null,
      },
      [],
    );

    expect(merged.today[0]?.syncError).toBe("validation_failed");
    expect(merged.current).toBeNull();
  });

  it("removes deleted entries", () => {
    const state = {
      current: null,
      today: [{ ...serverEntry("e1"), ended_at: "2026-10-06T11:00:00Z" }],
    };
    const op: OutboxOp = {
      opId: "o9",
      op: "delete",
      entityId: "e1",
      payload: {},
      clientUpdatedAt: "t",
    };

    const merged = mergeResults(
      state,
      [op],
      {
        results: [{ op_id: "o9", status: "applied", entity: serverEntry("e1"), error: null }],
        current: null,
      },
      [],
    );

    expect(merged.today).toEqual([]);
  });

  it("keeps entries pending while more ops wait in the outbox", () => {
    const { state, ops } = startTimer(
      { current: null, today: [] },
      params,
      "2026-10-06T10:00:00Z",
      {
        entryId: "e1",
        opId: "o1",
      },
    );
    const remaining: OutboxOp[] = [
      { opId: "o2", op: "stop", entityId: "e1", payload: {}, clientUpdatedAt: "t" },
    ];

    const merged = mergeResults(
      state,
      ops,
      {
        results: [{ op_id: "o1", status: "applied", entity: serverEntry("e1"), error: null }],
        current: serverEntry("e1"),
      },
      remaining,
    );

    expect(merged.today[0]?.pending).toBe(true);
  });
});
