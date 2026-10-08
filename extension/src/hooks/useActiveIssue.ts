import { useEffect, useState } from "react";
import { browser } from "wxt/browser";

import { issueKeyFromUrl } from "../lib/jira-key";

export interface ActiveIssue {
  key: string;
  summary: string;
}

/** Jira tab titles look like "[PAY-482] Validar webhook - Jira". */
function summaryFromTitle(title: string | undefined, key: string): string {
  if (!title) return "";
  return title
    .replace(`[${key}]`, "")
    .replace(/\s+-\s+Jira.*$/, "")
    .trim();
}

/** The Jira issue open in the active tab, if any (re-read when tabs change in the panel). */
export function useActiveIssue(): ActiveIssue | null {
  const [issue, setIssue] = useState<ActiveIssue | null>(null);

  useEffect(() => {
    const read = async () => {
      const [tab] = await browser.tabs.query({ active: true, currentWindow: true });
      const key = tab?.url ? issueKeyFromUrl(tab.url) : null;
      setIssue(key ? { key, summary: summaryFromTitle(tab?.title, key) } : null);
    };
    void read();
    const onActivated = () => void read();
    const onUpdated = (_id: number, change: { url?: string; title?: string }) => {
      if (change.url || change.title) void read();
    };
    browser.tabs.onActivated.addListener(onActivated);
    browser.tabs.onUpdated.addListener(onUpdated);
    return () => {
      browser.tabs.onActivated.removeListener(onActivated);
      browser.tabs.onUpdated.removeListener(onUpdated);
    };
  }, []);

  return issue;
}
