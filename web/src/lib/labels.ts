import { useTranslation } from "react-i18next";

/** Labels for the Jira sync badge, in the current language. */
export function useSyncLabels() {
  const { t } = useTranslation();
  return {
    none: t("sync.none"),
    pending: t("sync.pending"),
    queued: t("sync.queued"),
    synced: t("sync.synced"),
    error: t("sync.error"),
    skipped: t("sync.skipped"),
  };
}
