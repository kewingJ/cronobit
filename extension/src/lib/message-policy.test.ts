import { browser } from "wxt/browser";
import { describe, expect, it } from "vitest";

import { isAllowed } from "./message-policy";

const page = () => ({ id: browser.runtime.id, url: browser.runtime.getURL("/popup.html") });
const jira = () => ({ id: browser.runtime.id, url: "https://acme.atlassian.net/browse/PAY-1" });

describe("isAllowed", () => {
  it("lets the extension's own pages send anything", () => {
    expect(isAllowed({ type: "GET_ACCESS_TOKEN" }, page())).toBe(true);
    expect(isAllowed({ type: "LOGOUT" }, page())).toBe(true);
  });

  it("limits the content script inside Jira to the timer", () => {
    expect(isAllowed({ type: "TIMER_STOP" }, jira())).toBe(true);
    expect(isAllowed({ type: "OPEN_ONBOARDING" }, jira())).toBe(true);
    expect(isAllowed({ type: "GET_ACCESS_TOKEN" }, jira())).toBe(false);
    expect(isAllowed({ type: "JIRA_PUSH", entryIds: [] }, jira())).toBe(false);
    expect(isAllowed({ type: "LOGOUT" }, jira())).toBe(false);
  });

  it("ignores other extensions", () => {
    expect(isAllowed({ type: "TIMER_STOP" }, { id: "another-extension", url: "x" })).toBe(false);
  });
});
