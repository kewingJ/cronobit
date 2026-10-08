import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { browser } from "wxt/browser";

import { useStorageItem } from "../../src/hooks/useStorageItem";
import { send } from "../../src/lib/messages";
import { profileItem, todayItem } from "../../src/lib/storage";
import { openSidePanel } from "../../src/platform/sidepanel";
import { Header } from "../../src/ui/Header";
import { TodayTotal } from "../../src/ui/TodayTotal";
import { TrackerView } from "../../src/ui/TrackerView";

export function Popup() {
  const { t } = useTranslation();
  const profile = useStorageItem(profileItem);
  const today = useStorageItem(todayItem);

  useEffect(() => {
    // Opening the popup refreshes the day and, at most every 2 minutes, the Jira tasks.
    void send({ type: "SYNC_NOW" }).catch(() => undefined);
  }, []);

  const openPanel = async () => {
    const win = await browser.windows.getCurrent();
    if (win.id !== undefined) await openSidePanel(win.id);
    window.close();
  };

  return (
    <main className="flex w-[360px] flex-col bg-surface px-5 pt-4 pb-4 text-sm text-text">
      <Header />
      <TrackerView source="popup" limit={5} />
      {profile.value && (
        <footer className="mt-3 flex items-center justify-between">
          <TodayTotal entries={today.value?.entries ?? []} />
          <button
            type="button"
            onClick={() => void openPanel()}
            className="text-[13px] font-medium text-accent hover:underline"
          >
            {t("today.openPanel")}
          </button>
        </footer>
      )}
    </main>
  );
}
