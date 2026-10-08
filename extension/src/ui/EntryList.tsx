import { Button, DurationText, EmptyState, SyncBadge } from "@cronobit/ui";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useNowMs } from "../hooks/useNowMs";
import { entryNote, entryTitle } from "../lib/entry-display";
import { errorText } from "../lib/error-text";
import { send } from "../lib/messages";
import { IssueStatusMenu } from "./IssueStatusMenu";
import { useJiraLabels } from "./useJiraLabels";
import type { LocalEntry } from "../lib/storage";

function seconds(entry: LocalEntry, nowMs: number): number {
  const end = entry.ended_at ? Date.parse(entry.ended_at) : nowMs;
  return Math.max(0, Math.floor((end - Date.parse(entry.started_at)) / 1000));
}

function Row({ entry, editable, nowMs }: { entry: LocalEntry; editable: boolean; nowMs: number }) {
  const { t } = useTranslation();
  const jiraLabels = useJiraLabels();
  // The draft exists only while editing; otherwise the field shows the stored description.
  const [draft, setDraft] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const save = () => {
    if (draft !== null && draft.trim() !== entry.description) {
      void send({ type: "ENTRY_UPDATE", id: entry.id, changes: { description: draft.trim() } });
    }
    setDraft(null);
  };

  const status = entry.syncError ? (
    <span className="text-xs text-danger">
      {t("today.notSaved", { message: errorText(entry.syncError) })}
    </span>
  ) : entry.pending ? (
    <span className="text-xs text-text-muted">{t("today.saving")}</span>
  ) : entry.jira_sync_status !== "none" ? (
    <SyncBadge status={entry.jira_sync_status} labels={jiraLabels} />
  ) : null;

  const title = entryTitle(entry);
  const note = entryNote(entry);

  if (confirming) {
    return (
      <li className="flex items-center justify-between gap-3 border-b border-border py-2.5">
        <p className="min-w-0 truncate text-[13px]" role="alert">
          {t("today.confirmDeleteQuestion", { title: title ?? t("timer.noDescription") })}
        </p>
        <span className="flex shrink-0 gap-1.5">
          <Button
            size="sm"
            variant="danger"
            onClick={() => void send({ type: "ENTRY_DELETE", id: entry.id })}
          >
            {t("today.confirmYes")}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setConfirming(false)} autoFocus>
            {t("today.cancel")}
          </Button>
        </span>
      </li>
    );
  }

  return (
    <li className="flex items-start justify-between gap-3 border-b border-border py-2.5">
      <div className="min-w-0 flex-1">
        {entry.task ? (
          <>
            <p className="truncate font-medium">{title}</p>
            {editable ? (
              <input
                aria-label={t("today.editNote")}
                value={draft ?? entry.description}
                placeholder={t("today.addNote")}
                onFocus={() => setDraft(entry.description)}
                onChange={(event) => setDraft(event.target.value)}
                onBlur={save}
                onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
                className="w-full truncate rounded-sm bg-transparent text-[13px] text-text-muted outline-none placeholder:text-text-muted/70 hover:bg-surface-2 focus:bg-surface-2"
              />
            ) : (
              note && <p className="truncate text-[13px] text-text-muted">{note}</p>
            )}
          </>
        ) : editable ? (
          <input
            aria-label={t("today.edit")}
            value={draft ?? entry.description}
            placeholder={t("timer.noDescription")}
            onFocus={() => setDraft(entry.description)}
            onChange={(event) => setDraft(event.target.value)}
            onBlur={save}
            onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
            className="w-full truncate rounded-sm bg-transparent font-medium outline-none hover:bg-surface-2 focus:bg-surface-2"
          />
        ) : (
          <p className="truncate font-medium">{title ?? t("timer.noDescription")}</p>
        )}
        <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5">
          {editable && entry.task?.key && (
            <IssueStatusMenu issueKey={entry.task.key} status={entry.task.status ?? null} />
          )}
          {!entry.ended_at && (
            <span className="inline-flex items-center gap-1 text-xs font-medium text-progress-text">
              <span aria-hidden className="size-1.5 rounded-full bg-progress" />
              {t("timer.running")}
            </span>
          )}
          {status}
        </div>
      </div>
      <div className="flex shrink-0 flex-col items-end">
        <DurationText seconds={seconds(entry, nowMs)} />
        {editable && (
          <button
            type="button"
            onClick={() => setConfirming(true)}
            className="-mr-1.5 rounded-sm px-1.5 py-1 text-xs text-text-muted hover:bg-surface-2 hover:text-danger"
          >
            {t("today.delete")}
          </button>
        )}
      </div>
    </li>
  );
}

/** Today's entries separated by hairlines; editable in the side panel. */
export function EntryList({
  entries,
  limit,
  editable = false,
}: {
  entries: LocalEntry[];
  limit?: number;
  editable?: boolean;
}) {
  const { t } = useTranslation();
  const nowMs = useNowMs(entries.some((entry) => !entry.ended_at));
  const shown = limit ? entries.slice(0, limit) : entries;

  return (
    <section>
      <h2 className="border-b border-border pb-1.5 text-xs font-medium text-text-muted">
        {t("today.title")}
      </h2>
      {shown.length === 0 ? (
        <EmptyState title={t("today.empty")} description={t("today.emptyHint")} className="py-4" />
      ) : (
        <ul>
          {shown.map((entry) => (
            <Row key={entry.id} entry={entry} editable={editable} nowMs={nowMs} />
          ))}
        </ul>
      )}
    </section>
  );
}
