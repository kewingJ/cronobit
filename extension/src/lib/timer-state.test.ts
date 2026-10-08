import { describe, expect, it } from "vitest";

import { deleteEntry, startTimer, stopTimer, totalSeconds, updateEntry } from "./timer-state";

const params = { userId: "u1", description: " Revisar PR ", taskId: null, projectId: null };
const empty = { current: null, today: [] };

describe("timer state", () => {
  it("starts a timer optimistically and queues one start op", () => {
    const { state, ops } = startTimer(empty, params, "2026-10-06T10:00:00.000Z", {
      entryId: "e1",
      opId: "o1",
    });

    expect(state.current?.description).toBe("Revisar PR");
    expect(state.current?.pending).toBe(true);
    expect(ops).toEqual([expect.objectContaining({ op: "start", entityId: "e1", opId: "o1" })]);
  });

  it("starting while running stops the previous one at the same instant", () => {
    const first = startTimer(empty, params, "2026-10-06T10:00:00.000Z", {
      entryId: "e1",
      opId: "o1",
    });
    const second = startTimer(first.state, params, "2026-10-06T10:20:00.000Z", {
      entryId: "e2",
      opId: "o2",
    });

    expect(second.state.current?.id).toBe("e2");
    expect(second.state.today.find((e) => e.id === "e1")?.ended_at).toBe(
      "2026-10-06T10:20:00.000Z",
    );
    expect(second.ops).toHaveLength(1); // the server stops the previous timer by itself
  });

  it("stops the running timer", () => {
    const started = startTimer(empty, params, "2026-10-06T10:00:00.000Z", {
      entryId: "e1",
      opId: "o1",
    });

    const { state, ops } = stopTimer(started.state, "2026-10-06T10:30:00.000Z", "o2");

    expect(state.current).toBeNull();
    expect(ops[0]).toEqual(
      expect.objectContaining({ op: "stop", payload: { ended_at: "2026-10-06T10:30:00.000Z" } }),
    );
    expect(totalSeconds(state.today, Date.parse("2026-10-06T11:00:00Z"))).toBe(1800);
  });

  it("stopping with nothing running does nothing", () => {
    expect(stopTimer(empty, "2026-10-06T10:00:00.000Z", "o1").ops).toEqual([]);
  });

  it("edits and deletes locally", () => {
    const started = startTimer(empty, params, "2026-10-06T10:00:00.000Z", {
      entryId: "e1",
      opId: "o1",
    });

    const edited = updateEntry(
      started.state,
      "e1",
      { description: "Daily" },
      "2026-10-06T10:01:00.000Z",
      "o2",
    );
    const deleted = deleteEntry(edited.state, "e1", "2026-10-06T10:02:00.000Z", "o3");

    expect(edited.state.current?.description).toBe("Daily");
    expect(deleted.state.current).toBeNull();
    expect(deleted.state.today).toEqual([]);
    expect(deleted.ops[0]?.op).toBe("delete");
  });
});
