import { describe, expect, it } from "vitest";

import { entryNote, entryTitle } from "./entry-display";

const task = { id: "t1", title: "Tarea 1", key: "SCRUM-1", url: null };

describe("entry display", () => {
  it("shows the task as title and the description as a note", () => {
    const entry = { task, description: "pasarela de pago" };
    expect(entryTitle(entry)).toBe("SCRUM-1 · Tarea 1");
    expect(entryNote(entry)).toBe("pasarela de pago");
  });

  it("a task without note has no note", () => {
    expect(entryNote({ task, description: "" })).toBeNull();
  });

  it("manual tasks have no key", () => {
    expect(entryTitle({ task: { ...task, key: null }, description: "" })).toBe("Tarea 1");
  });

  it("without a task the description is the title", () => {
    expect(entryTitle({ task: null, description: "Daily" })).toBe("Daily");
    expect(entryNote({ task: null, description: "Daily" })).toBeNull();
    expect(entryTitle({ task: null, description: "  " })).toBeNull();
  });
});
