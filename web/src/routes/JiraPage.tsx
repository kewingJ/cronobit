import { formatDuration, groupByDay, isSendable, type TimeEntry, unwrap } from "@cronobit/shared";
import { Button, DurationText, EmptyState, Skeleton, SyncBadge } from "@cronobit/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { StatusMenu } from "../components/StatusMenu";
import { api, errorMessage } from "../lib/api";
import { entryNote, entryTitle } from "../lib/entry";
import { useSyncLabels } from "../lib/labels";
import { useMe } from "../lib/session";
import { dayLabel } from "../lib/time";

const POLL_WHILE_SENDING_MS = 3000;

function ReviewRow({
  entry,
  checked,
  onToggle,
}: {
  entry: TimeEntry;
  checked: boolean;
  onToggle: () => void;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const labels = useSyncLabels();
  const [draft, setDraft] = useState<string | null>(null);
  const sendable = isSendable(entry);
  const title = entryTitle(entry) ?? "";

  const saveNote = useMutation({
    mutationFn: async (description: string) =>
      unwrap(
        await api.PATCH("/api/v1/time-entries/{entry_id}", {
          params: { path: { entry_id: entry.id } },
          body: { description },
        }),
      ),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["entries"] }),
  });

  const commit = () => {
    if (draft !== null && draft.trim() !== entry.description) saveNote.mutate(draft.trim());
    setDraft(null);
  };

  return (
    <li className="flex items-start gap-3 border-b border-border py-3">
      <input
        type="checkbox"
        checked={sendable && checked}
        disabled={!sendable}
        onChange={onToggle}
        aria-label={t("jira.include", { title })}
        className="mt-1 size-4 accent-accent"
      />
      <div className="min-w-0 flex-1">
        <p className="flex items-center gap-2">
          <span className="truncate font-medium">{title}</span>
          {entry.task?.key && (
            <StatusMenu issueKey={entry.task.key} status={entry.task.status ?? null} />
          )}
        </p>
        <input
          aria-label={t("jira.comment")}
          value={draft ?? entryNote(entry) ?? ""}
          placeholder={t("jira.commentPlaceholder")}
          onFocus={() => setDraft(entry.description)}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={commit}
          onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
          disabled={entry.jira_sync_status === "queued"}
          className="mt-0.5 w-full truncate rounded-sm bg-transparent px-1 -mx-1 text-[13px] text-text-muted outline-none hover:bg-surface-2 focus:bg-surface-2"
        />
        <div className="mt-1">
          {entry.jira_sync_status === "skipped" ||
          (entry.duration_seconds < 60 && entry.jira_sync_status === "pending") ? (
            <span className="text-xs text-text-muted">{t("jira.tooShort")}</span>
          ) : entry.jira_sync_status === "error" ? (
            <span className="text-xs text-danger">{entry.jira_last_error ?? labels.error}</span>
          ) : entry.jira_sync_status === "queued" ? (
            <SyncBadge status="queued" labels={labels} />
          ) : null}
        </div>
      </div>
      <DurationText seconds={entry.duration_seconds} className="shrink-0" />
    </li>
  );
}

/** "Revisar y enviar" in the web: the same review the side panel offers. */
export function JiraPage() {
  const { t, i18n } = useTranslation();
  const me = useMe();
  const queryClient = useQueryClient();
  const [unchecked, setUnchecked] = useState<Set<string>>(new Set());
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);

  const connections = useQuery({
    queryKey: ["jira-connections"],
    queryFn: async () => unwrap(await api.GET("/api/v1/jira/connections")),
  });
  const connected = connections.data?.some((connection) => connection.status === "active") ?? false;
  const pending = useQuery({
    queryKey: ["entries", "jira-pending"],
    enabled: connected,
    queryFn: async () => unwrap(await api.GET("/api/v1/jira/pending")),
    refetchInterval: (query) =>
      query.state.data?.some((entry) => entry.jira_sync_status === "queued")
        ? POLL_WHILE_SENDING_MS
        : false,
  });

  const entries = pending.data ?? [];
  const selected = entries.filter((entry) => isSendable(entry) && !unchecked.has(entry.id));

  const push = useMutation({
    mutationFn: async (ids: string[]) =>
      unwrap(await api.POST("/api/v1/jira/push", { body: { entry_ids: ids } })),
    onSuccess: (result) =>
      setMessage({ tone: "success", text: t("jira.sent", { count: result.queued }) }),
    onError: (exc) => setMessage({ tone: "danger", text: errorMessage(exc, t("common.error")) }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["entries"] }),
  });

  const toggle = (id: string) =>
    setUnchecked((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  let body;
  if (connections.isPending || (connected && pending.isPending)) {
    body = (
      <div className="flex flex-col gap-3" aria-hidden>
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-12 w-full" />
      </div>
    );
  } else if (connections.isError || pending.isError) {
    body = (
      <EmptyState
        title={t("common.error")}
        action={
          <Button
            size="sm"
            variant="secondary"
            onClick={() => void queryClient.invalidateQueries()}
          >
            {t("common.retry")}
          </Button>
        }
      />
    );
  } else if (!connected) {
    body = (
      <EmptyState
        title={t("jira.notConnected")}
        action={
          <Link to="/ajustes" className="text-sm font-medium text-accent hover:underline">
            {t("jira.goSettings")}
          </Link>
        }
      />
    );
  } else if (entries.length === 0) {
    body = <EmptyState title={t("jira.empty")} description={t("jira.emptyHint")} />;
  } else {
    body = (
      <>
        {groupByDay(entries, me.timezone).map((day) => (
          <section key={day.date}>
            <h2 className="flex justify-between border-b border-border pb-1.5 text-[13px] font-medium text-text-muted">
              <span className="first-letter:uppercase">{dayLabel(day.date, i18n.language)}</span>
              <span className="tabular-nums">{formatDuration(day.seconds)}</span>
            </h2>
            <ul>
              {day.entries.map((entry) => (
                <ReviewRow
                  key={entry.id}
                  entry={entry}
                  checked={!unchecked.has(entry.id)}
                  onToggle={() => toggle(entry.id)}
                />
              ))}
            </ul>
          </section>
        ))}
        <div className="flex flex-wrap items-center gap-3">
          <Button
            size="lg"
            disabled={selected.length === 0}
            loading={push.isPending}
            onClick={() => push.mutate(selected.map((entry) => entry.id))}
          >
            {t("jira.send", { count: selected.length })}
          </Button>
          {message && (
            <p
              role={message.tone === "danger" ? "alert" : "status"}
              className={`text-sm ${message.tone === "danger" ? "text-danger" : "text-success"}`}
            >
              {message.text}
            </p>
          )}
        </div>
      </>
    );
  }

  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold tracking-[-0.01em]">{t("jira.title")}</h1>
        <p className="text-sm text-text-muted">{t("jira.intro")}</p>
      </div>
      {body}
    </div>
  );
}
