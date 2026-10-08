import type { TimeEntry } from "./api";
import { localDate } from "./dates";

export interface ReviewDay {
  date: string;
  entries: TimeEntry[];
  seconds: number;
}

/** Groups entries by local calendar day, newest day first (entries keep their order). */
export function groupByDay(entries: TimeEntry[], timezone: string): ReviewDay[] {
  const days = new Map<string, ReviewDay>();
  for (const entry of entries) {
    const date = localDate(entry.started_at, timezone);
    const day = days.get(date) ?? { date, entries: [], seconds: 0 };
    day.entries.push(entry);
    day.seconds += entry.duration_seconds;
    days.set(date, day);
  }
  return [...days.values()].sort((a, b) => b.date.localeCompare(a.date));
}

/** Entries that can be sent now: reviewed ones waiting, or failed ones to retry. */
export function isSendable(entry: TimeEntry): boolean {
  return (
    (entry.jira_sync_status === "pending" || entry.jira_sync_status === "error") &&
    entry.duration_seconds >= 60
  );
}
