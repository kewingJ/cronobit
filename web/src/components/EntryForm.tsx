import { localDate, localTime, type TimeEntry, unwrap, uuidv7, zonedToUtc } from "@cronobit/shared";
import { Button, Input } from "@cronobit/ui";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, errorMessage } from "../lib/api";
import { type PickedTask, TaskPicker } from "./TaskPicker";

function initialTask(entry?: TimeEntry): PickedTask | null {
  return entry?.task
    ? {
        id: entry.task.id,
        title: entry.task.title,
        key: entry.task.key,
        url: entry.task.url,
        projectId: entry.project_id,
      }
    : null;
}

/** Add or edit an entry with local date and times (converted with the person's time zone). */
export function EntryForm({
  timezone,
  entry,
  defaultDate,
  onDone,
}: {
  timezone: string;
  entry?: TimeEntry;
  defaultDate: string;
  onDone: () => void;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [day, setDay] = useState(entry ? localDate(entry.started_at, timezone) : defaultDate);
  const [start, setStart] = useState(entry ? localTime(entry.started_at, timezone) : "09:00");
  const [end, setEnd] = useState(
    entry?.ended_at ? localTime(entry.ended_at, timezone) : entry ? "" : "10:00",
  );
  const [task, setTask] = useState<PickedTask | null>(initialTask(entry));
  const [text, setText] = useState(entry?.description ?? "");
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: async () => {
      const startedAt = zonedToUtc(day, start, timezone);
      // An end before the start means the entry crosses midnight.
      let endedAt = end ? zonedToUtc(day, end, timezone) : null;
      if (endedAt && endedAt <= startedAt) endedAt = new Date(endedAt.getTime() + 86_400_000);
      const body = {
        started_at: startedAt.toISOString(),
        ended_at: endedAt?.toISOString(),
        description: text,
        task_id: task?.id ?? null,
        project_id: task?.projectId ?? null,
      };
      if (entry) {
        return unwrap(
          await api.PATCH("/api/v1/time-entries/{entry_id}", {
            params: { path: { entry_id: entry.id } },
            body,
          }),
        );
      }
      if (!body.ended_at) throw new Error(t("week.invalidRange"));
      return unwrap(
        await api.POST("/api/v1/time-entries", {
          body: {
            ...body,
            ended_at: body.ended_at,
            id: uuidv7(),
            source: "web",
            billable: false,
            tag_ids: [],
          },
        }),
      );
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["entries"] });
      onDone();
    },
    onError: (exc) =>
      setError(errorMessage(exc, exc instanceof Error ? exc.message : t("common.error"))),
  });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    save.mutate();
  };

  return (
    <form
      onSubmit={submit}
      className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4"
    >
      <div className="grid gap-3 sm:grid-cols-[1fr_auto_auto]">
        <Input
          label={t("week.date")}
          type="date"
          value={day}
          onChange={(e) => setDay(e.target.value)}
          required
        />
        <Input
          label={t("week.start")}
          type="time"
          value={start}
          onChange={(e) => setStart(e.target.value)}
          required
        />
        <Input
          label={t("week.end")}
          type="time"
          value={end}
          onChange={(e) => setEnd(e.target.value)}
          required={!entry || Boolean(entry.ended_at)}
        />
      </div>
      <TaskPicker
        label={t("week.task")}
        placeholder={t("week.searchTask")}
        value={task}
        onChange={setTask}
      />
      <Input
        label={task ? t("week.note") : t("week.description")}
        value={text}
        onChange={(event) => setText(event.target.value)}
        maxLength={2000}
        error={error ?? undefined}
      />
      <div className="flex gap-2">
        <Button type="submit" loading={save.isPending}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}
