import { ApiError } from "@cronobit/shared";
import { browser } from "wxt/browser";
import { defineBackground } from "wxt/utils/define-background";

import { backgroundAccessToken, logout } from "../src/lib/auth";
import * as engine from "../src/lib/engine";
import type { Message, Reply } from "../src/lib/messages";
import { isAllowed } from "../src/lib/message-policy";
import { currentEntryItem, serverUrlItem } from "../src/lib/storage";
import { configureSidePanel } from "../src/platform/sidepanel";

const TICK = "tick";
// Every 30 s (Chrome's minimum for alarms): badge, queue and server refresh.
const TICK_MINUTES = 0.5;
const TASKS_ON_TICK_MS = 10 * 60_000; // background import of Jira issues
const TASKS_ON_OPEN_MS = 2 * 60_000; // when the popup or panel opens

async function setup(openOnboarding: boolean): Promise<void> {
  await browser.alarms.create(TICK, { periodInMinutes: TICK_MINUTES });
  await configureSidePanel();
  await engine.updateBadge();
  if (openOnboarding && !(await serverUrlItem.getValue())) {
    await browser.tabs.create({ url: browser.runtime.getURL("/onboarding.html") });
  }
}

async function handle(message: Message): Promise<unknown> {
  switch (message.type) {
    case "TIMER_START": {
      let { taskId = null, projectId = null, task } = message;
      let description = message.description ?? "";
      if (message.issueKey && !taskId) {
        // Link the entry to the issue's task. The issue is the title, so no description is
        // needed; offline or without Jira, the key and summary become the description.
        const resolved = await engine.resolveIssue(message.issueKey);
        if (resolved) {
          ({ taskId, projectId, task } = resolved);
        } else if (!description) {
          description = [message.issueKey, message.summary].filter(Boolean).join(" · ");
        }
      }
      return engine.start({ description, taskId, projectId, task, issueKey: message.issueKey });
    }
    case "TIMER_STOP":
      return engine.stop();
    case "ENTRY_UPDATE":
      return engine.update(message.id, message.changes).then(() => null);
    case "ENTRY_DELETE":
      return engine.remove(message.id).then(() => null);
    case "SYNC_NOW":
      await engine.flush(true);
      await engine.refreshFromServer();
      void engine.syncJiraTasks(TASKS_ON_OPEN_MS);
      return null;
    case "GET_ACCESS_TOKEN":
      return backgroundAccessToken(message.force ?? false);
    case "SESSION_STARTED":
      await engine.refreshFromServer();
      return null;
    case "JIRA_PUSH":
      return engine.pushToJira(message.entryIds);
    case "OPEN_ONBOARDING":
      await browser.tabs.create({ url: browser.runtime.getURL("/onboarding.html") });
      return null;
    case "LOGOUT":
      await logout();
      await engine.updateBadge();
      return null;
  }
}

// MV3 service worker: it can stop after ~30 s, so no state lives in memory and every
// listener is registered at the top level of this function.
export default defineBackground(() => {
  browser.runtime.onInstalled.addListener(() => void setup(true));
  browser.runtime.onStartup.addListener(() => void setup(false));

  browser.alarms.onAlarm.addListener((alarm) => {
    if (alarm.name !== TICK) return;
    void (async () => {
      await engine.updateBadge();
      await engine.flush();
      await engine.refreshFromServer();
      await engine.syncJiraTasks(TASKS_ON_TICK_MS);
    })();
  });

  browser.runtime.onMessage.addListener((raw, sender, sendResponse) => {
    const message = raw as Message;
    if (!isAllowed(message, sender)) {
      sendResponse({
        ok: false,
        error: { code: "forbidden", message: "Not allowed from this context" },
      } satisfies Reply<unknown>);
      return false;
    }
    handle(message)
      .then((data) => sendResponse({ ok: true, data } satisfies Reply<unknown>))
      .catch((error: unknown) => {
        const code =
          error instanceof engine.EngineError
            ? error.code
            : error instanceof ApiError
              ? error.code
              : "error";
        const message = error instanceof Error ? error.message : String(error);
        sendResponse({ ok: false, error: { code, message } } satisfies Reply<unknown>);
      });
    return true; // keeps the channel open for the async reply
  });

  currentEntryItem.watch(() => void engine.updateBadge());
});
