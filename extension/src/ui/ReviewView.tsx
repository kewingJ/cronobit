import { formatDuration, groupByDay, isSendable, type TimeEntry } from "@cronobit/shared";
import { Button, DurationText, EmptyState, Skeleton, SyncBadge } from "@cronobit/ui";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { browser } from "wxt/browser";

import type { PendingState } from "../hooks/usePendingWorklogs";
import { entryNote, entryTitle } from "../lib/entry-display";
import { send } from "../lib/messages";
import type { Profile } from "../lib/storage";
import { useJiraLabels } from "./useJiraLabels";

function dayLabel(date: string, locale: string): string {
  return new Intl.DateTimeFormat(locale, {
    weekday: "long",
    day: "numeric",
    month: "short",
  }).format(new Date(`${date}T12:00:00Z`));
}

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
  const labels = useJiraLabels();
  const [draft, setDraft] = useState<string | null>(null);
  const sendable = isSendable(entry);
  const note = entryNote(entry);

  const saveNote = () => {
    if (draft !== null && draft.trim() !== entry.description) {
      void send({ type: "ENTRY_UPDATE", id: entry.id, changes: { description: draft.trim() } });
    }
    setDraft(null);
  };

  return (
    <li className="flex items-start gap-3 border-b border-border py-2.5">
      <input
        type="checkbox"
        checked={sendable && checked}
        disabled={!sendable}
        onChange={onToggle}
        aria-label={t("review.include", { title: entryTitle(entry) ?? "" })}
        className="mt-1 accent-accent"
      />
      <div className="min-w-0 flex-1">
        <p className="truncate font-medium">{entryTitle(entry)}</p>
        <input
          aria-label={t("review.comment")}
          value={draft ?? note ?? ""}
          placeholder={t("review.commentPlaceholder")}
          onFocus={() => setDraft(entry.description)}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={saveNote}
          onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
          disabled={entry.jira_sync_status === "queued"}
          className="w-full truncate rounded-sm bg-transparent text-[13px] text-text-muted outline-none hover:bg-surface-2 focus:bg-surface-2"
        />
        <div className="mt-0.5">
          {entry.jira_sync_status === "skipped" ||
          (entry.duration_seconds < 60 && entry.jira_sync_status === "pending") ? (
            <span className="text-xs text-text-muted">{t("review.tooShort")}</span>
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

/** "Revisar y enviar": the person checks the day before it goes to Jira. */
export function ReviewView({
  state,
  profile,
  reload,
}: {
  state: PendingState;
  profile: Profile;
  reload: () => Promise<void>;
}) {
  const { t, i18n } = useTranslation();
  const [unchecked, setUnchecked] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);

  const entries = useMemo(() => (state.status === "ready" ? state.entries : []), [state]);
  const days = useMemo(() => groupByDay(entries, profile.timezone), [entries, profile.timezone]);
  const selected = entries.filter((entry) => isSendable(entry) && !unchecked.has(entry.id));

  if (state.status === "loading") {
    return (
      <div className="flex flex-col gap-3 pt-4" aria-hidden>
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-10 w-full" />
      </div>
    );
  }
  if (state.status === "not-connected") {
    return (
      <EmptyState
        title={t("review.notConnected")}
        description={t("review.notConnectedHint")}
        action={
          <Button
            size="sm"
            variant="secondary"
            onClick={() => void browser.runtime.openOptionsPage()}
          >
            {t("review.openOptions")}
          </Button>
        }
      />
    );
  }
  if (state.status === "error") {
    return (
      <EmptyState
        title={t("review.loadError")}
        description={state.message}
        action={
          <Button size="sm" variant="secondary" onClick={() => void reload()}>
            {t("review.retry")}
          </Button>
        }
      />
    );
  }
  if (entries.length === 0) {
    return <EmptyState title={t("review.empty")} description={t("review.emptyHint")} />;
  }

  const toggle = (id: string) =>
    setUnchecked((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const submit = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const result = await send({ type: "JIRA_PUSH", entryIds: selected.map((entry) => entry.id) });
      setMessage({ tone: "success", text: t("review.sent", { count: result.queued }) });
    } catch (exc) {
      setMessage({ tone: "danger", text: exc instanceof Error ? exc.message : String(exc) });
    } finally {
      setBusy(false);
      await reload();
    }
  };

  return (
    <div className="flex flex-col">
      {days.map((day) => (
        <section key={day.date} className="mt-4 first:mt-2">
          <h3 className="flex justify-between border-b border-border pb-1.5 text-xs font-medium text-text-muted">
            <span className="capitalize">{dayLabel(day.date, i18n.language)}</span>
            <span className="tabular-nums">{formatDuration(day.seconds)}</span>
          </h3>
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
      <Button
        size="lg"
        className="mt-4 w-full"
        disabled={selected.length === 0}
        loading={busy}
        onClick={() => void submit()}
      >
        {t("review.send", { count: selected.length })}
      </Button>
      {message && (
        <p
          role={message.tone === "danger" ? "alert" : "status"}
          className={`mt-2 text-xs ${message.tone === "danger" ? "text-danger" : "text-success"}`}
        >
          {message.text}
        </p>
      )}
    </div>
  );
}
