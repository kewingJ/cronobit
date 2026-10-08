import { Skeleton } from "@cronobit/ui";

import { useStorageItem } from "../hooks/useStorageItem";
import type { StartSource } from "../lib/messages";
import { currentEntryItem, profileItem, syncStateItem, todayItem } from "../lib/storage";
import { ConnectPrompt } from "./ConnectPrompt";
import { EntryList } from "./EntryList";
import { TimerPanel } from "./TimerPanel";

/** Shared body of the popup and the side panel. */
export function TrackerView({
  source,
  limit,
  editable,
}: {
  source: StartSource;
  limit?: number;
  editable?: boolean;
}) {
  const profile = useStorageItem(profileItem);
  const current = useStorageItem(currentEntryItem);
  const today = useStorageItem(todayItem);
  const sync = useStorageItem(syncStateItem);

  if (!profile.loaded || !current.loaded) {
    return (
      <div className="flex flex-col gap-3 pt-5" aria-hidden>
        <Skeleton className="h-3 w-16" />
        <Skeleton className="h-11 w-40" />
        <Skeleton className="h-11 w-full" />
      </div>
    );
  }
  if (!profile.value) {
    return <ConnectPrompt sessionExpired={sync.value.lastError === "session_expired"} />;
  }
  return (
    <>
      <div className="pt-5">
        <TimerPanel current={current.value} profile={profile.value} source={source} />
      </div>
      <div className="mt-6">
        <EntryList entries={today.value?.entries ?? []} limit={limit} editable={editable} />
      </div>
    </>
  );
}
