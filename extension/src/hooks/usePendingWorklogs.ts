import { type TimeEntry, unwrap } from "@cronobit/shared";
import { useCallback, useEffect, useState } from "react";

import { errorText } from "../lib/error-text";
import { pageApi } from "../ui/pageApi";

const POLL_WHILE_SENDING_MS = 3000;

export type PendingState =
  | { status: "loading" }
  | { status: "not-connected" }
  | { status: "error"; message: string }
  | { status: "ready"; entries: TimeEntry[] };

/** Entries waiting to be sent to Jira; polls while some are being sent. */
export function usePendingWorklogs(): { state: PendingState; reload: () => Promise<void> } {
  const [state, setState] = useState<PendingState>({ status: "loading" });

  const load = useCallback(async (): Promise<PendingState> => {
    try {
      const api = await pageApi();
      const connections = unwrap(await api.GET("/api/v1/jira/connections"));
      if (!connections.some((connection) => connection.status === "active")) {
        return { status: "not-connected" };
      }
      return { status: "ready", entries: unwrap(await api.GET("/api/v1/jira/pending")) };
    } catch (exc) {
      return { status: "error", message: errorText(exc) };
    }
  }, []);

  const reload = useCallback(async () => setState(await load()), [load]);

  useEffect(() => {
    let active = true;
    void load().then((next) => active && setState(next));
    return () => {
      active = false;
    };
  }, [load]);

  // While entries are being sent, check again every few seconds until they settle.
  const sending =
    state.status === "ready" && state.entries.some((entry) => entry.jira_sync_status === "queued");
  useEffect(() => {
    if (!sending) return;
    const id = window.setTimeout(() => void reload(), POLL_WHILE_SENDING_MS);
    return () => window.clearTimeout(id);
  }, [sending, state, reload]);

  return { state, reload };
}

export function sendableCount(state: PendingState): number {
  return state.status === "ready"
    ? state.entries.filter(
        (e) => e.jira_sync_status === "pending" || e.jira_sync_status === "error",
      ).length
    : 0;
}
