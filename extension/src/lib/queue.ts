/** Offline queue logic: what to send and how to merge what the server answers. */
import type { Schemas } from "@cronobit/shared";

import type { LocalEntry, OutboxOp } from "./storage";
import type { Snapshot } from "./timer-state";

/** Wait before retrying after consecutive failures: 1, 2, 5, then every 10 minutes. */
export const BACKOFF_MINUTES = [1, 2, 5, 10] as const;
export const MAX_OPS_PER_BATCH = 200;

export function retryDelayMs(failures: number): number {
  const index = Math.min(Math.max(failures, 1), BACKOFF_MINUTES.length) - 1;
  return BACKOFF_MINUTES[index]! * 60_000;
}

export function toSyncOps(ops: OutboxOp[]): Schemas["SyncOp"][] {
  return ops.map((op) => ({
    op_id: op.opId,
    op: op.op,
    entity_id: op.entityId,
    payload: op.payload,
    client_updated_at: op.clientUpdatedAt,
  }));
}

/**
 * Applies the server's canonical answer to the local snapshot: accepted entries replace the
 * local copy, rejected ones keep their data with a visible error, deleted ones disappear.
 * Entries with ops still waiting in the outbox stay `pending`.
 */
export function mergeResults(
  state: Snapshot,
  sent: OutboxOp[],
  response: Schemas["SyncBatchOut"],
  remaining: OutboxOp[],
): Snapshot {
  const stillPending = new Set(remaining.map((op) => op.entityId));
  const byOp = new Map(sent.map((op) => [op.opId, op]));
  let today = [...state.today];

  for (const result of response.results) {
    const op = byOp.get(result.op_id);
    if (!op) continue;
    if (op.op === "delete" && result.status !== "error") {
      today = today.filter((entry) => entry.id !== op.entityId);
      continue;
    }
    const index = today.findIndex((entry) => entry.id === op.entityId);
    const local = index >= 0 ? today[index] : undefined;
    let next: LocalEntry | undefined;
    if (result.status === "error") {
      next = local && { ...local, pending: false, syncError: result.error?.code ?? "unknown" };
    } else if (result.entity) {
      next = { ...result.entity, pending: stillPending.has(op.entityId), syncError: null };
    }
    if (!next) continue;
    if (index >= 0) today[index] = next;
    else today = [next, ...today];
  }

  const current: LocalEntry | null = response.current
    ? {
        ...response.current,
        pending: stillPending.has(response.current.id),
        syncError: null,
      }
    : null;
  if (current && !today.some((entry) => entry.id === current.id)) today = [current, ...today];
  today.sort((a, b) => b.started_at.localeCompare(a.started_at));
  return { current, today };
}
