import { useTranslation } from "react-i18next";

/** Labels for SyncBadge (Jira sync state of an entry). */
export function useJiraLabels() {
  const { t } = useTranslation();
  return {
    none: t("jira.none"),
    pending: t("jira.pending"),
    queued: t("jira.queued"),
    synced: t("jira.synced"),
    error: t("jira.error"),
    skipped: t("jira.skipped"),
  };
}
