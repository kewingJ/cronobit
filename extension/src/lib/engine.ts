/**
 * Background-only orchestration. The service worker can stop at any time, so every piece
 * of state lives in storage and each function reads what it needs.
 */
import {
  ApiError,
  elapsedSeconds,
  formatBadgeDuration,
  localDate,
  nowIso,
  unwrap,
  uuidv7,
} from "@cronobit/shared";
import { browser } from "wxt/browser";

import { apiClient } from "./api";
import { backgroundAccessToken } from "./auth";
import { MAX_OPS_PER_BATCH, mergeResults, retryDelayMs, toSyncOps } from "./queue";
import {
  currentEntryItem,
  entryIssueKeysItem,
  jiraTaskSyncItem,
  type LocalEntry,
  outboxItem,
  type OutboxOp,
  profileItem,
  syncStateItem,
  todayItem,
} from "./storage";
import {
  deleteEntry,
  type Snapshot,
  startTimer,
  stopTimer,
  type StartParams,
  updateEntry,
} from "./timer-state";

const BADGE_COLOR = "#E39A1E"; // --color-progress: timer running
const BADGE_TEXT_COLOR = "#161A22";

export class EngineError extends Error {
  constructor(
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

// One mutation at a time inside this worker: read-modify-write of storage must not interleave.
let chain: Promise<unknown> = Promise.resolve();
function serialized<T>(task: () => Promise<T>): Promise<T> {
  const run = chain.then(task, task);
  chain = run.catch(() => undefined);
  return run;
}

async function todayKey(): Promise<string> {
  const profile = await profileItem.getValue();
  return localDate(new Date(), profile?.timezone ?? "UTC");
}

async function readSnapshot(): Promise<Snapshot> {
  const [current, today, date] = await Promise.all([
    currentEntryItem.getValue(),
    todayItem.getValue(),
    todayKey(),
  ]);
  return { current, today: today?.date === date ? today.entries : current ? [current] : [] };
}

async function writeSnapshot(snapshot: Snapshot): Promise<void> {
  await Promise.all([
    currentEntryItem.setValue(snapshot.current),
    todayItem.setValue({ date: await todayKey(), entries: snapshot.today }),
  ]);
}

async function enqueue(ops: OutboxOp[]): Promise<void> {
  if (ops.length) await outboxItem.setValue([...(await outboxItem.getValue()), ...ops]);
}

async function requireProfile() {
  const profile = await profileItem.getValue();
  if (!profile) throw new EngineError("not_signed_in", "Sign in to Cronobit first");
  return profile;
}

// Timer operations -------------------------------------------------------------------------

const ISSUE_RESOLVE_TIMEOUT_MS = 4000;
const REMEMBERED_ISSUE_KEYS = 50;

/**
 * The task for a Jira issue through the server (the extension never calls Jira). Gives up
 * quickly: offline or without a Jira connection the timer still starts with the key.
 */
export async function resolveIssue(key: string): Promise<{
  taskId: string;
  projectId: string | null;
  task: NonNullable<LocalEntry["task"]>;
} | null> {
  try {
    const client = await apiClient(backgroundAccessToken);
    const task = unwrap(
      await client.GET("/api/v1/jira/issues/{key}", {
        params: { path: { key } },
        signal: AbortSignal.timeout(ISSUE_RESOLVE_TIMEOUT_MS),
      }),
    );
    return {
      taskId: task.id,
      projectId: task.project_id,
      task: { id: task.id, title: task.title, key: task.external_key, url: task.external_url },
    };
  } catch {
    return null;
  }
}

export function start(
  params: Omit<StartParams, "userId"> & { issueKey?: string },
): Promise<LocalEntry> {
  return serialized(async () => {
    const profile = await requireProfile();
    const result = startTimer(
      await readSnapshot(),
      { ...params, userId: profile.userId },
      nowIso(),
      { entryId: uuidv7(), opId: uuidv7() },
    );
    await writeSnapshot(result.state);
    await enqueue(result.ops);
    if (params.issueKey) {
      const keys = Object.entries({
        ...(await entryIssueKeysItem.getValue()),
        [result.state.current!.id]: params.issueKey,
      }).slice(-REMEMBERED_ISSUE_KEYS);
      await entryIssueKeysItem.setValue(Object.fromEntries(keys));
    }
    void flush(true);
    return result.state.current!;
  });
}

export function stop(): Promise<LocalEntry | null> {
  return serialized(async () => {
    await requireProfile();
    const result = stopTimer(await readSnapshot(), nowIso(), uuidv7());
    await writeSnapshot(result.state);
    await enqueue(result.ops);
    void flush(true);
    return result.stopped;
  });
}

export function update(
  id: string,
  changes: { description?: string; started_at?: string; ended_at?: string },
): Promise<void> {
  return serialized(async () => {
    await requireProfile();
    const result = updateEntry(await readSnapshot(), id, changes, nowIso(), uuidv7());
    await writeSnapshot(result.state);
    await enqueue(result.ops);
    void flush(true);
  });
}

export function remove(id: string): Promise<void> {
  return serialized(async () => {
    await requireProfile();
    const result = deleteEntry(await readSnapshot(), id, nowIso(), uuidv7());
    await writeSnapshot(result.state);
    await enqueue(result.ops);
    void flush(true);
  });
}

// Sync -------------------------------------------------------------------------------------

async function recordFailure(online: boolean, lastError: string | null = null): Promise<void> {
  const state = await syncStateItem.getValue();
  const failures = state.failures + 1;
  await syncStateItem.setValue({
    ...state,
    online,
    failures,
    retryAt: Date.now() + retryDelayMs(failures),
    lastError,
  });
}

let flushing: Promise<void> | null = null;

/** Sends queued operations. `force` ignores the backoff (a user action just happened). */
export function flush(force = false): Promise<void> {
  flushing ??= doFlush(force).finally(() => {
    flushing = null;
  });
  return flushing;
}

async function doFlush(force: boolean): Promise<void> {
  const [outbox, state, profile] = await Promise.all([
    outboxItem.getValue(),
    syncStateItem.getValue(),
    profileItem.getValue(),
  ]);
  if (!profile || outbox.length === 0) return;
  if (!force && state.retryAt && state.retryAt > Date.now()) return;

  const sent = outbox.slice(0, MAX_OPS_PER_BATCH);
  let response;
  try {
    const client = await apiClient(backgroundAccessToken);
    response = unwrap(await client.POST("/api/v1/sync/batch", { body: { ops: toSyncOps(sent) } }));
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401) return; // session ended; the UI asks to sign in again
      if (error.permanent) {
        // The batch itself is malformed: drop it rather than retrying forever.
        await outboxItem.setValue(outbox.slice(sent.length));
        await recordFailure(true, error.message);
        return;
      }
      await recordFailure(true, null);
      return;
    }
    await recordFailure(false, null); // network error: offline
    return;
  }

  await serialized(async () => {
    const sentIds = new Set(sent.map((op) => op.opId));
    const remaining = (await outboxItem.getValue()).filter((op) => !sentIds.has(op.opId));
    await outboxItem.setValue(remaining);
    await writeSnapshot(mergeResults(await readSnapshot(), sent, response, remaining));
    await syncStateItem.setValue({
      online: true,
      failures: 0,
      retryAt: null,
      lastSyncAt: Date.now(),
      lastError: null,
    });
  });
  if (outbox.length > sent.length) void flush(true);
}

/** Replaces the local view with the server's (only when nothing is waiting to be sent). */
export async function refreshFromServer(): Promise<void> {
  const profile = await profileItem.getValue();
  if (!profile || (await outboxItem.getValue()).length > 0) return;
  try {
    const client = await apiClient(backgroundAccessToken);
    const date = await todayKey();
    const [current, entries] = await Promise.all([
      client.GET("/api/v1/time-entries/current").then(unwrap),
      client
        .GET("/api/v1/time-entries", {
          params: { query: { date, tz: profile.timezone, limit: 100 } },
        })
        .then(unwrap),
    ]);
    await serialized(async () => {
      if ((await outboxItem.getValue()).length > 0) return; // a change arrived meanwhile
      await currentEntryItem.setValue(current ? { ...current, pending: false } : null);
      await todayItem.setValue({
        date,
        entries: entries.items.map((entry) => ({ ...entry, pending: false })),
      });
      const state = await syncStateItem.getValue();
      await syncStateItem.setValue({ ...state, online: true, lastError: null });
    });
  } catch (error) {
    if (!(error instanceof ApiError)) {
      const state = await syncStateItem.getValue();
      await syncStateItem.setValue({ ...state, online: false });
    }
  }
}

// Jira tasks -------------------------------------------------------------------------------

/** Without a Jira connection, check again only every 30 minutes. */
const NOT_CONNECTED_RETRY_MS = 30 * 60_000;

/**
 * Imports the person's open Jira issues so new ones appear in the task picker without
 * pressing "Importar". Throttled: `maxAgeMs` since the last attempt.
 */
export async function syncJiraTasks(maxAgeMs: number): Promise<void> {
  if (!(await profileItem.getValue())) return;
  const state = await jiraTaskSyncItem.getValue();
  const wait = state.connected === false ? NOT_CONNECTED_RETRY_MS : maxAgeMs;
  if (state.lastAt && Date.now() - state.lastAt < wait) return;
  await jiraTaskSyncItem.setValue({ ...state, lastAt: Date.now() });
  try {
    const client = await apiClient(backgroundAccessToken);
    unwrap(await client.POST("/api/v1/jira/import-my-issues"));
    await jiraTaskSyncItem.setValue({ lastAt: Date.now(), connected: true });
  } catch (error) {
    if (error instanceof ApiError && error.code.startsWith("jira_")) {
      // jira_not_connected / jira_reauth_required: nothing to import until it is fixed.
      await jiraTaskSyncItem.setValue({ lastAt: Date.now(), connected: false });
    }
  }
}

/**
 * Sends reviewed entries to Jira. Local edits (notes) go to the server first, so the worklog
 * carries the latest text.
 */
export async function pushToJira(entryIds: string[]): Promise<{ queued: number; skipped: number }> {
  await flush(true);
  if ((await outboxItem.getValue()).length > 0) {
    throw new EngineError("offline", "Changes are still waiting for the connection");
  }
  const client = await apiClient(backgroundAccessToken);
  const result = unwrap(await client.POST("/api/v1/jira/push", { body: { entry_ids: entryIds } }));
  await refreshFromServer();
  return result;
}

// Badge ------------------------------------------------------------------------------------

export async function updateBadge(): Promise<void> {
  const current = await currentEntryItem.getValue();
  const action = browser.action;
  if (current) {
    await Promise.all([
      action.setBadgeText({ text: formatBadgeDuration(elapsedSeconds(current.started_at)) }),
      action.setBadgeBackgroundColor({ color: BADGE_COLOR }),
      action.setBadgeTextColor?.({ color: BADGE_TEXT_COLOR }),
      action.setIcon({
        path: { 16: "/icons/icon-active-16.png", 32: "/icons/icon-active-32.png" },
      }),
    ]);
  } else {
    await Promise.all([
      action.setBadgeText({ text: "" }),
      action.setIcon({ path: { 16: "/icons/icon-16.png", 32: "/icons/icon-32.png" } }),
    ]);
  }
}
