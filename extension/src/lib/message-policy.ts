import { browser } from "wxt/browser";

import type { Message } from "./messages";

// What the button inside Jira may ask for. Everything else (tokens, logout, sending to Jira,
// editing entries) is only for the extension's own pages: a content script lives inside a
// web page, so it gets the least it needs.
const CONTENT_SCRIPT_MESSAGES: ReadonlySet<Message["type"]> = new Set([
  "TIMER_START",
  "TIMER_STOP",
  "OPEN_ONBOARDING",
]);

export function isAllowed(message: Message, sender: { id?: string; url?: string }): boolean {
  if (sender.id !== browser.runtime.id) return false;
  const fromExtensionPage = sender.url?.startsWith(browser.runtime.getURL("/")) ?? false;
  return fromExtensionPage || CONTENT_SCRIPT_MESSAGES.has(message.type);
}
