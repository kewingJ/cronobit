import type { TimeEntry } from "@cronobit/shared";

/** Same reading rules as the extension: the task is the title, the description a note. */
export function entryTitle(entry: Pick<TimeEntry, "description" | "task">): string | null {
  if (entry.task)
    return entry.task.key ? `${entry.task.key} · ${entry.task.title}` : entry.task.title;
  return entry.description.trim() || null;
}

export function entryNote(entry: Pick<TimeEntry, "description" | "task">): string | null {
  return entry.task && entry.description.trim() ? entry.description.trim() : null;
}
