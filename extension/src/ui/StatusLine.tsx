import { useTranslation } from "react-i18next";

import { useStorageItem } from "../hooks/useStorageItem";
import { outboxItem, syncStateItem } from "../lib/storage";

/** Online / saving / offline, always with text next to the dot. */
export function StatusLine() {
  const { t } = useTranslation();
  const { value: sync } = useStorageItem(syncStateItem);
  const { value: outbox } = useStorageItem(outboxItem);

  const offline = !sync.online;
  const label = offline
    ? t("status.offline")
    : outbox.length > 0
      ? t("status.saving")
      : t("status.online");
  return (
    <span
      className="inline-flex items-center gap-1.5 text-xs text-text-muted"
      title={offline ? t("status.offlineHint") : undefined}
    >
      <span
        aria-hidden
        className={`size-1.5 rounded-full ${offline ? "bg-text-muted" : outbox.length > 0 ? "bg-progress" : "bg-success"}`}
      />
      {label}
    </span>
  );
}
