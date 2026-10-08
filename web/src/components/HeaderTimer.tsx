import { type TimeEntry, uuidv7, unwrap } from "@cronobit/shared";
import { Button, DurationText, useElapsed } from "@cronobit/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, Square } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../lib/api";
import { entryTitle } from "../lib/entry";
import { type PickedTask, TaskPicker } from "./TaskPicker";

function Running({ entry, onStop, busy }: { entry: TimeEntry; onStop: () => void; busy: boolean }) {
  const { t } = useTranslation();
  const seconds = useElapsed(entry.started_at);
  return (
    <div className="flex min-w-0 flex-1 items-center gap-3">
      <span className="inline-flex shrink-0 items-center gap-1.5 text-xs font-medium text-progress-text">
        <span aria-hidden className="size-[7px] rounded-full bg-progress" />
        {t("timer.running")}
      </span>
      <span className="min-w-0 truncate font-medium">
        {entryTitle(entry) ?? t("common.noDescription")}
      </span>
      <DurationText seconds={seconds} className="ml-auto text-lg font-medium" />
      <Button
        size="sm"
        onClick={onStop}
        loading={busy}
        icon={<Square aria-hidden className="size-3.5 fill-current" />}
      >
        {t("timer.stop")}
      </Button>
    </div>
  );
}

/** The top bar's timer: the same single action as the extension (start / stop). */
export function HeaderTimer() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [description, setDescription] = useState("");
  const [task, setTask] = useState<PickedTask | null>(null);
  const current = useQuery({
    queryKey: ["current"],
    queryFn: async () => unwrap(await api.GET("/api/v1/time-entries/current")),
    refetchInterval: 30_000,
  });

  const refresh = () =>
    queryClient
      .invalidateQueries({ queryKey: ["entries"] })
      .then(() => queryClient.invalidateQueries({ queryKey: ["current"] }));

  const start = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/time-entries/start", {
          body: {
            id: uuidv7(),
            source: "web",
            billable: false,
            tag_ids: [],
            description: task ? "" : description,
            task_id: task?.id ?? null,
            project_id: task?.projectId ?? null,
          },
        }),
      ),
    onSuccess: async () => {
      setDescription("");
      setTask(null);
      await refresh();
    },
  });
  const stop = useMutation({
    mutationFn: async () =>
      unwrap(await api.POST("/api/v1/time-entries/current/stop", { body: {} })),
    onSuccess: refresh,
  });

  if (current.data) {
    return <Running entry={current.data} onStop={() => stop.mutate()} busy={stop.isPending} />;
  }

  const submit = (event: FormEvent) => {
    event.preventDefault();
    start.mutate();
  };

  return (
    <form onSubmit={submit} className="flex min-w-0 flex-1 items-center gap-2">
      <div className="min-w-0 flex-1">
        <TaskPicker
          label={t("timer.placeholder")}
          hideLabel
          placeholder={t("timer.placeholder")}
          value={task}
          onChange={setTask}
          onQueryChange={setDescription}
        />
      </div>
      <Button
        type="submit"
        size="md"
        loading={start.isPending}
        icon={<Play aria-hidden className="size-3.5 fill-current" />}
      >
        {t("timer.start")}
      </Button>
    </form>
  );
}
