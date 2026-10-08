/**
 * Optimistic local state: every change is applied here first, then queued for the server.
 * Pure functions (no storage, no clock) so they can be tested directly.
 */
import type { LocalEntry, OutboxOp } from "./storage";

export interface Snapshot {
  current: LocalEntry | null;
  today: LocalEntry[];
}

export interface StartParams {
  userId: string;
  description: string;
  taskId: string | null;
  projectId: string | null;
  /** Shown right away; the server's canonical copy replaces it after syncing. */
  task?: LocalEntry["task"];
}

interface Ids {
  entryId: string;
  opId: string;
}

function replace(today: LocalEntry[], entry: LocalEntry): LocalEntry[] {
  return today.map((item) => (item.id === entry.id ? entry : item));
}

export function startTimer(
  state: Snapshot,
  params: StartParams,
  now: string,
  ids: Ids,
): { state: Snapshot; ops: OutboxOp[] } {
  let today = state.today;
  if (state.current) {
    // Starting a new timer stops the running one at the same instant (the server agrees).
    const stopped: LocalEntry = { ...state.current, ended_at: now, pending: true };
    today = today.some((item) => item.id === stopped.id)
      ? replace(today, stopped)
      : [stopped, ...today];
  }
  const entry: LocalEntry = {
    id: ids.entryId,
    user_id: params.userId,
    project_id: params.projectId,
    task_id: params.taskId,
    task: params.taskId ? (params.task ?? null) : null,
    project: null,
    description: params.description.trim(),
    started_at: now,
    ended_at: null,
    duration_seconds: 0,
    billable: false,
    source: "extension",
    tag_ids: [],
    jira_sync_status: "none",
    jira_last_error: null,
    client_updated_at: now,
    updated_at: now,
    pending: true,
    syncError: null,
  };
  const op: OutboxOp = {
    opId: ids.opId,
    op: "start",
    entityId: entry.id,
    payload: {
      started_at: now,
      description: entry.description,
      task_id: params.taskId,
      project_id: params.projectId,
      source: "extension",
    },
    clientUpdatedAt: now,
  };
  return { state: { current: entry, today: [entry, ...today] }, ops: [op] };
}

export function stopTimer(
  state: Snapshot,
  now: string,
  opId: string,
): { state: Snapshot; ops: OutboxOp[]; stopped: LocalEntry | null } {
  if (!state.current) return { state, ops: [], stopped: null };
  const stopped: LocalEntry = {
    ...state.current,
    ended_at: now,
    client_updated_at: now,
    pending: true,
  };
  return {
    state: { current: null, today: replace(state.today, stopped) },
    ops: [
      {
        opId,
        op: "stop",
        entityId: stopped.id,
        payload: { ended_at: now },
        clientUpdatedAt: now,
      },
    ],
    stopped,
  };
}

export function updateEntry(
  state: Snapshot,
  id: string,
  changes: { description?: string; started_at?: string; ended_at?: string },
  now: string,
  opId: string,
): { state: Snapshot; ops: OutboxOp[] } {
  const apply = (entry: LocalEntry): LocalEntry =>
    entry.id === id ? { ...entry, ...changes, client_updated_at: now, pending: true } : entry;
  return {
    state: {
      current: state.current ? apply(state.current) : null,
      today: state.today.map(apply),
    },
    ops: [{ opId, op: "update", entityId: id, payload: changes, clientUpdatedAt: now }],
  };
}

export function deleteEntry(
  state: Snapshot,
  id: string,
  now: string,
  opId: string,
): { state: Snapshot; ops: OutboxOp[] } {
  return {
    state: {
      current: state.current?.id === id ? null : state.current,
      today: state.today.filter((entry) => entry.id !== id),
    },
    ops: [{ opId, op: "delete", entityId: id, payload: {}, clientUpdatedAt: now }],
  };
}

/** Seconds of today's entries, counting the running one up to `nowMs`. */
export function totalSeconds(entries: LocalEntry[], nowMs: number): number {
  return entries.reduce((sum, entry) => {
    const end = entry.ended_at ? Date.parse(entry.ended_at) : nowMs;
    return sum + Math.max(0, Math.floor((end - Date.parse(entry.started_at)) / 1000));
  }, 0);
}
