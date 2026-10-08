import type { TimeEntry } from "@cronobit/shared";
import type { ThemePreference } from "@cronobit/ui";
import { storage } from "wxt/utils/storage";

/** Local copy of a time entry; `pending` while its change has not reached the server. */
export type LocalEntry = TimeEntry & { pending?: boolean; syncError?: string | null };

export interface Profile {
  userId: string;
  name: string;
  email: string;
  orgId: string | null;
  orgName: string | null;
  timezone: string;
}

export interface Preferences {
  theme: ThemePreference;
  language: "es" | "en" | null;
}

export type OpType = "start" | "stop" | "create" | "update" | "delete";

export interface OutboxOp {
  opId: string;
  op: OpType;
  entityId: string;
  payload: Record<string, unknown>;
  clientUpdatedAt: string;
}

export interface SyncState {
  online: boolean;
  failures: number;
  retryAt: number | null;
  lastSyncAt: number | null;
  /** Last fatal sync problem (e.g. session expired), shown in the UI. */
  lastError: string | null;
}

export interface Today {
  date: string;
  entries: LocalEntry[];
}

export const serverUrlItem = storage.defineItem<string | null>("local:serverUrl", {
  fallback: null,
});
export const refreshTokenItem = storage.defineItem<string | null>("local:refreshToken", {
  fallback: null,
});
/** Short-lived; `session` storage is cleared when the browser closes. */
export const accessTokenItem = storage.defineItem<{ token: string; expiresAt: number } | null>(
  "session:accessToken",
  { fallback: null },
);
export const profileItem = storage.defineItem<Profile | null>("local:profile", { fallback: null });
export const preferencesItem = storage.defineItem<Preferences>("local:preferences", {
  fallback: { theme: "system", language: null },
});
export const currentEntryItem = storage.defineItem<LocalEntry | null>("local:currentEntry", {
  fallback: null,
});
export const todayItem = storage.defineItem<Today | null>("local:today", { fallback: null });
export const outboxItem = storage.defineItem<OutboxOp[]>("local:outbox", { fallback: [] });
/** Jira issue started per entry id (recent ones), so the in-page button knows what runs. */
export const entryIssueKeysItem = storage.defineItem<Record<string, string>>(
  "local:entryIssueKeys",
  { fallback: {} },
);
/** Last automatic import of the person's Jira issues (null connected = not known yet). */
export const jiraTaskSyncItem = storage.defineItem<{
  lastAt: number | null;
  connected: boolean | null;
}>("local:jiraTaskSync", { fallback: { lastAt: null, connected: null } });
export const syncStateItem = storage.defineItem<SyncState>("local:syncState", {
  fallback: { online: true, failures: 0, retryAt: null, lastSyncAt: null, lastError: null },
});

export async function clearSession(): Promise<void> {
  await Promise.all([
    refreshTokenItem.removeValue(),
    accessTokenItem.removeValue(),
    profileItem.removeValue(),
    currentEntryItem.removeValue(),
    todayItem.removeValue(),
    outboxItem.removeValue(),
    syncStateItem.removeValue(),
    entryIssueKeysItem.removeValue(),
    jiraTaskSyncItem.removeValue(),
  ]);
}
