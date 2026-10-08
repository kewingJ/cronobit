import { browser } from "wxt/browser";

import type { LocalEntry } from "./storage";

export type StartSource = "popup" | "sidepanel" | "jira";

export type Message =
  | {
      type: "TIMER_START";
      source: StartSource;
      description?: string;
      taskId?: string | null;
      projectId?: string | null;
      task?: LocalEntry["task"];
      issueKey?: string;
      summary?: string;
    }
  | { type: "TIMER_STOP" }
  | {
      type: "ENTRY_UPDATE";
      id: string;
      changes: { description?: string; started_at?: string; ended_at?: string };
    }
  | { type: "ENTRY_DELETE"; id: string }
  | { type: "SYNC_NOW" }
  | { type: "GET_ACCESS_TOKEN"; force?: boolean }
  | { type: "SESSION_STARTED" }
  | { type: "OPEN_ONBOARDING" }
  | { type: "JIRA_PUSH"; entryIds: string[] }
  | { type: "LOGOUT" };

export type Reply<T> =
  { ok: true; data: T } | { ok: false; error: { code: string; message: string } };

export interface ReplyData {
  TIMER_START: LocalEntry;
  TIMER_STOP: LocalEntry | null;
  ENTRY_UPDATE: null;
  ENTRY_DELETE: null;
  SYNC_NOW: null;
  GET_ACCESS_TOKEN: string | null;
  SESSION_STARTED: null;
  OPEN_ONBOARDING: null;
  JIRA_PUSH: { queued: number; skipped: number };
  LOGOUT: null;
}

export class MessageError extends Error {
  constructor(
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

/** Sends a message to the background and unwraps its `{ok, data}` reply. */
export async function send<M extends Message>(message: M): Promise<ReplyData[M["type"]]> {
  const reply = (await browser.runtime.sendMessage(message)) as Reply<ReplyData[M["type"]]>;
  if (!reply) throw new MessageError("no_reply", "The extension did not answer");
  if (!reply.ok) throw new MessageError(reply.error.code, reply.error.message);
  return reply.data;
}
