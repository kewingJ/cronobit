import { unwrap } from "@cronobit/shared";
import { Combobox, type ComboboxOption, Input, TimerButton, TimerReadout } from "@cronobit/ui";
import { X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { useActiveIssue } from "../hooks/useActiveIssue";
import { useStorageItem } from "../hooks/useStorageItem";
import { entryNote, entryTitle } from "../lib/entry-display";
import { errorText } from "../lib/error-text";
import { send, type StartSource } from "../lib/messages";
import { jiraTaskSyncItem, type LocalEntry, type Profile } from "../lib/storage";
import { pageApi } from "./pageApi";

type PickedTask = NonNullable<LocalEntry["task"]> & { projectId: string | null };

function timeOfDay(iso: string, timezone: string, locale: string): string {
  return new Intl.DateTimeFormat(locale, {
    hour: "numeric",
    minute: "2-digit",
    timeZone: timezone,
  }).format(new Date(iso));
}

/**
 * One field: pick a task (its title is what you work on) or type free text. With a task, an
 * optional note can be added; it becomes the Jira worklog comment.
 */
export function TimerPanel({
  current,
  profile,
  source,
}: {
  current: LocalEntry | null;
  profile: Profile;
  source: StartSource;
}) {
  const { t, i18n } = useTranslation();
  const issue = useActiveIssue();
  const [query, setQuery] = useState("");
  const [task, setTask] = useState<PickedTask | null>(null);
  const [note, setNote] = useState("");
  const [tasks, setTasks] = useState<PickedTask[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Connecting or disconnecting Jira (in Options) reloads the picker right away.
  const jiraConnected = useStorageItem(jiraTaskSyncItem).value.connected;

  useEffect(() => {
    if (current || task) return;
    const handle = window.setTimeout(async () => {
      try {
        const api = await pageApi();
        const page = unwrap(
          await api.GET("/api/v1/tasks", {
            params: { query: { q: query || undefined, limit: 20, usable: true } },
          }),
        );
        setTasks(
          page.items.map((item) => ({
            id: item.id,
            title: item.title,
            key: item.external_key,
            url: item.external_url,
            projectId: item.project_id,
          })),
        );
      } catch {
        setTasks([]); // offline: typing free text still works
      }
    }, 200);
    return () => window.clearTimeout(handle);
  }, [query, current, task, jiraConnected]);

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (exc) {
      setError(errorText(exc));
    } finally {
      setBusy(false);
    }
  };

  const start = (event?: FormEvent) => {
    event?.preventDefault();
    void run(async () => {
      await send(
        task
          ? {
              type: "TIMER_START",
              source,
              description: note,
              taskId: task.id,
              projectId: task.projectId,
              task: { id: task.id, title: task.title, key: task.key, url: task.url },
            }
          : { type: "TIMER_START", source, description: query },
      );
      setQuery("");
      setTask(null);
      setNote("");
    });
  };

  const startOnIssue = () =>
    issue &&
    void run(() =>
      send({ type: "TIMER_START", source, issueKey: issue.key, summary: issue.summary }),
    );

  const options: ComboboxOption[] = tasks.map((item) => ({
    id: item.id,
    label: item.title,
    meta: item.key ?? undefined,
  }));

  const runningTitle = current ? (entryTitle(current) ?? t("timer.noDescription")) : undefined;
  const runningNote = current ? entryNote(current) : null;
  const since = current
    ? t("timer.since", { time: timeOfDay(current.started_at, profile.timezone, i18n.language) })
    : undefined;
  const runningKey = current?.task?.key;

  return (
    <form onSubmit={start} className="flex flex-col">
      <TimerReadout
        startedAt={current?.started_at ?? null}
        labels={{ running: t("timer.running"), idle: t("timer.idle") }}
        task={runningTitle}
        meta={runningNote ? `${runningNote} · ${since}` : since}
      />

      {!current && (
        <div className="mt-4 flex flex-col gap-3">
          {task ? (
            <>
              <div className="flex items-center justify-between gap-2 rounded-md border border-border-strong px-3 py-2">
                <span className="min-w-0 truncate text-sm font-medium">
                  {task.key && <span className="text-text-muted">{task.key} · </span>}
                  {task.title}
                </span>
                <button
                  type="button"
                  onClick={() => setTask(null)}
                  aria-label={t("timer.changeTask")}
                  title={t("timer.changeTask")}
                  className="shrink-0 rounded-sm p-0.5 text-text-muted hover:bg-surface-2 hover:text-text"
                >
                  <X aria-hidden className="size-4" />
                </button>
              </div>
              <Input
                label={t("timer.note")}
                hint={t("timer.noteHint")}
                value={note}
                onChange={(event) => setNote(event.target.value)}
                maxLength={2000}
              />
            </>
          ) : (
            <Combobox
              label={t("timer.whatAreYouDoing")}
              hideLabel
              placeholder={t("timer.whatPlaceholder")}
              value={null}
              options={options}
              onQueryChange={setQuery}
              onChange={(option) => {
                setTask(tasks.find((item) => item.id === option?.id) ?? null);
                setQuery("");
              }}
              emptyText={query ? t("timer.freeText", { text: query }) : t("timer.noTasks")}
              clearText={t("timer.clearTask")}
            />
          )}
        </div>
      )}

      {issue && runningKey !== issue.key && !current?.description.startsWith(issue.key) && (
        <button
          type="button"
          onClick={startOnIssue}
          disabled={busy}
          className="mt-3 truncate text-left text-[13px] font-medium text-accent hover:underline"
        >
          {t("timer.startOnIssue", { key: issue.key })}
          {issue.summary && <span className="font-normal text-text-muted"> · {issue.summary}</span>}
        </button>
      )}

      <TimerButton
        className="mt-4"
        state={busy ? "syncing" : current ? "running" : "idle"}
        labels={{ start: t("timer.start"), stop: t("timer.stop"), syncing: t("timer.syncing") }}
        onClick={() => (current ? void run(() => send({ type: "TIMER_STOP" })) : start())}
      />
      {error && (
        <p role="alert" className="mt-2 text-xs text-danger">
          {error}
        </p>
      )}
    </form>
  );
}
