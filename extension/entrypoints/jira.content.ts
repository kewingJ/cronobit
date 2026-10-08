import { defineContentScript } from "wxt/utils/define-content-script";

import { createJiraButton } from "../src/features/jira/button";
import { buttonMode, elapsedLabel } from "../src/features/jira/button-state";
import { buttonLabels } from "../src/features/jira/labels";
import { findAnchor, readSummary } from "../src/features/jira/selectors";
import { issueKeyFromUrl } from "../src/lib/jira-key";
import { send } from "../src/lib/messages";
import {
  currentEntryItem,
  entryIssueKeysItem,
  preferencesItem,
  profileItem,
} from "../src/lib/storage";

const REINSERT_DEBOUNCE_MS = 300;

export default defineContentScript({
  matches: ["https://*.atlassian.net/*"],
  runAt: "document_idle",
  main(ctx) {
    // Same language as the rest of the extension (Options), not Chrome's UI language.
    const button = createJiraButton(buttonLabels(null));
    let issueKey: string | null = null;
    let ticker: number | undefined;

    const render = async () => {
      if (!issueKey) return;
      button.setLabels(buttonLabels((await preferencesItem.getValue()).language));
      const [profile, current, keys] = await Promise.all([
        profileItem.getValue(),
        currentEntryItem.getValue(),
        entryIssueKeysItem.getValue(),
      ]);
      const mode = buttonMode(issueKey, Boolean(profile), current, keys);
      button.render(
        mode,
        current && mode === "running-here" ? elapsedLabel(current.started_at, Date.now()) : null,
      );
      window.clearInterval(ticker);
      if (mode === "running-here") ticker = ctx.setInterval(() => void render(), 1000);
    };

    // Jira is a single-page app: place the button for the issue in the URL, again after
    // navigation, and again whenever React re-renders the header and removes it.
    const place = () => {
      issueKey = issueKeyFromUrl(location.href);
      if (!issueKey) {
        button.host.remove();
        return;
      }
      const anchor = findAnchor(document);
      if (anchor) {
        button.host.removeAttribute("data-floating");
        if (button.host.parentElement !== anchor) anchor.append(button.host);
      } else {
        button.host.setAttribute("data-floating", "");
        if (button.host.parentElement !== document.body) document.body.append(button.host);
      }
      void render();
    };

    button.onClick(() => {
      if (!issueKey) return;
      const key = issueKey;
      void (async () => {
        const [current, keys] = await Promise.all([
          currentEntryItem.getValue(),
          entryIssueKeysItem.getValue(),
        ]);
        const mode = buttonMode(key, Boolean(await profileItem.getValue()), current, keys);
        try {
          if (mode === "signed-out") await send({ type: "OPEN_ONBOARDING" });
          else if (mode === "running-here") await send({ type: "TIMER_STOP" });
          else
            await send({
              type: "TIMER_START",
              source: "jira",
              issueKey: key,
              summary: readSummary(document, key),
            });
        } catch {
          await send({ type: "OPEN_ONBOARDING" }).catch(() => undefined);
        }
      })();
    });

    let pending: number | undefined;
    const observer = new MutationObserver(() => {
      if (button.host.isConnected && issueKeyFromUrl(location.href) === issueKey) return;
      window.clearTimeout(pending);
      pending = ctx.setTimeout(place, REINSERT_DEBOUNCE_MS);
    });
    observer.observe(document.body, { childList: true, subtree: true });
    ctx.onInvalidated(() => {
      observer.disconnect();
      button.host.remove();
    });
    ctx.addEventListener(window, "wxt:locationchange", place);

    currentEntryItem.watch(() => void render());
    profileItem.watch(() => void render());
    entryIssueKeysItem.watch(() => void render());
    preferencesItem.watch(() => void render());
    place();
  },
});
