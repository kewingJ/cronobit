import { localTime, type TimeEntry, unwrap } from "@cronobit/shared";
import { Button, DurationText, SyncBadge, useElapsed } from "@cronobit/ui";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../lib/api";
import { entryNote, entryTitle } from "../lib/entry";
import { useSyncLabels } from "../lib/labels";
import { EntryForm } from "./EntryForm";
import { StatusMenu } from "./StatusMenu";

function Duration({ entry }: { entry: TimeEntry }) {
  const live = useElapsed(entry.ended_at ? null : entry.started_at);
  return <DurationText seconds={entry.ended_at ? entry.duration_seconds : live} />;
}

/** One entry: times, what it is about, project, Jira state; editable unless read-only. */
export function EntryRow({
  entry,
  timezone,
  person,
  readOnly = false,
}: {
  entry: TimeEntry;
  timezone: string;
  person?: string;
  readOnly?: boolean;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const labels = useSyncLabels();
  const [mode, setMode] = useState<"view" | "edit" | "confirm">("view");
  const title = entryTitle(entry) ?? t("common.noDescription");
  const note = entryNote(entry);

  const remove = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.DELETE("/api/v1/time-entries/{entry_id}", {
          params: { path: { entry_id: entry.id } },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["entries"] }),
  });

  if (mode === "edit") {
    return (
      <li className="py-2">
        <EntryForm
          timezone={timezone}
          entry={entry}
          defaultDate=""
          onDone={() => setMode("view")}
        />
      </li>
    );
  }

  if (mode === "confirm") {
    return (
      <li className="flex flex-wrap items-center justify-between gap-3 border-b border-border py-3">
        <p role="alert" className="min-w-0 truncate text-sm">
          {t("week.confirmDelete", { title })}
        </p>
        <span className="flex gap-2">
          <Button
            size="sm"
            variant="danger"
            loading={remove.isPending}
            onClick={() => remove.mutate()}
          >
            {t("week.yesDelete")}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setMode("view")} autoFocus>
            {t("common.cancel")}
          </Button>
        </span>
      </li>
    );
  }

  return (
    <li className="group flex items-start gap-4 border-b border-border py-3">
      <span className="w-24 shrink-0 pt-0.5 text-[13px] text-text-muted tabular-nums">
        {localTime(entry.started_at, timezone)}–
        {entry.ended_at ? localTime(entry.ended_at, timezone) : ""}
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate font-medium">{title}</p>
        {note && <p className="truncate text-[13px] text-text-muted">{note}</p>}
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-text-muted">
          {person && <span>{person}</span>}
          {entry.project && (
            <span className="inline-flex items-center gap-1.5">
              <span
                aria-hidden
                className="size-2 rounded-full"
                style={{ backgroundColor: entry.project.color }}
              />
              {entry.project.name}
            </span>
          )}
          {!entry.ended_at && (
            <span className="inline-flex items-center gap-1 font-medium text-progress-text">
              <span aria-hidden className="size-1.5 rounded-full bg-progress" />
              {t("timer.running")}
            </span>
          )}
          {entry.task?.key && !readOnly && (
            <StatusMenu issueKey={entry.task.key} status={entry.task.status ?? null} />
          )}
          {entry.jira_sync_status !== "none" && (
            <SyncBadge status={entry.jira_sync_status} labels={labels} />
          )}
        </div>
      </div>
      <div className="flex shrink-0 flex-col items-end">
        <Duration entry={entry} />
        {!readOnly && (
          <span className="-mr-1.5 flex text-xs">
            <button
              type="button"
              className="rounded-sm px-1.5 py-1 text-text-muted hover:bg-surface-2 hover:text-text"
              onClick={() => setMode("edit")}
            >
              {t("common.edit")}
            </button>
            <button
              type="button"
              className="rounded-sm px-1.5 py-1 text-text-muted hover:bg-surface-2 hover:text-danger"
              onClick={() => setMode("confirm")}
            >
              {t("common.delete")}
            </button>
          </span>
        )}
      </div>
    </li>
  );
}
