/**
 * How an entry reads everywhere (popup, panel, Jira button, web):
 * - With a task: the task is the title ("SCRUM-1 · Tarea 1") and the description is an
 *   optional note (it becomes the Jira worklog comment).
 * - Without a task: the description is the title.
 */
import type { LocalEntry } from "./storage";

type Displayable = Pick<LocalEntry, "description" | "task">;

export function entryTitle(entry: Displayable): string | null {
  if (entry.task)
    return entry.task.key ? `${entry.task.key} · ${entry.task.title}` : entry.task.title;
  return entry.description.trim() || null;
}

export function entryNote(entry: Displayable): string | null {
  return entry.task && entry.description.trim() ? entry.description.trim() : null;
}
