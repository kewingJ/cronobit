import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { usePendingWorklogs, sendableCount } from "../../src/hooks/usePendingWorklogs";
import { useStorageItem } from "../../src/hooks/useStorageItem";
import { send } from "../../src/lib/messages";
import { profileItem, todayItem } from "../../src/lib/storage";
import { Header } from "../../src/ui/Header";
import { ReviewView } from "../../src/ui/ReviewView";
import { TodayTotal } from "../../src/ui/TodayTotal";
import { TrackerView } from "../../src/ui/TrackerView";

type Tab = "today" | "review";

export function SidePanel() {
  const { t } = useTranslation();
  const profile = useStorageItem(profileItem);
  const today = useStorageItem(todayItem);
  const [tab, setTab] = useState<Tab>("today");
  const pending = usePendingWorklogs();
  const count = sendableCount(pending.state);
  const { reload } = pending;

  useEffect(() => {
    // The panel stays open for hours: refresh when it opens and whenever it regains focus.
    const sync = () => {
      void send({ type: "SYNC_NOW" }).catch(() => undefined);
      void reload();
    };
    sync();
    window.addEventListener("focus", sync);
    return () => window.removeEventListener("focus", sync);
  }, [reload]);

  const tabs: Array<[Tab, string]> = [
    ["today", t("panel.today")],
    ["review", count > 0 ? t("panel.reviewCount", { count }) : t("panel.review")],
  ];

  return (
    <main className="flex min-h-screen min-w-[320px] flex-col bg-surface px-5 pt-4 pb-6 text-sm text-text">
      <Header />
      {profile.value && (
        <div role="tablist" className="mt-4 flex gap-4 border-b border-border">
          {tabs.map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className={`-mb-px border-b-2 pb-2 text-[13px] font-medium ${
                tab === id
                  ? "border-accent text-text"
                  : "border-transparent text-text-muted hover:text-text"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      )}
      {tab === "today" || !profile.value ? (
        <>
          <TrackerView source="sidepanel" editable />
          {profile.value && (
            <footer className="mt-3">
              <TodayTotal entries={today.value?.entries ?? []} />
            </footer>
          )}
        </>
      ) : (
        <div role="tabpanel">
          <ReviewView state={pending.state} profile={profile.value} reload={reload} />
        </div>
      )}
    </main>
  );
}
