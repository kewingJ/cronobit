import { unwrap } from "@cronobit/shared";
import { Combobox, type ComboboxOption } from "@cronobit/ui";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../lib/api";

export interface PickedTask {
  id: string;
  title: string;
  key: string | null;
  url: string | null;
  projectId: string | null;
}

/** Search-as-you-type over the tasks the person can use (Jira ones need their connection). */
export function TaskPicker({
  value,
  onChange,
  onQueryChange,
  label,
  hideLabel,
  placeholder,
}: {
  value: PickedTask | null;
  onChange: (task: PickedTask | null) => void;
  onQueryChange?: (query: string) => void;
  label: string;
  hideLabel?: boolean;
  placeholder: string;
}) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const tasks = useQuery({
    queryKey: ["tasks", "usable", query],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/tasks", {
          params: { query: { q: query || undefined, limit: 20, usable: true } },
        }),
      ).items.map<PickedTask>((task) => ({
        id: task.id,
        title: task.title,
        key: task.external_key,
        url: task.external_url,
        projectId: task.project_id,
      })),
    staleTime: 30_000,
  });

  const options: ComboboxOption[] = (tasks.data ?? []).map((task) => ({
    id: task.id,
    label: task.title,
    meta: task.key ?? undefined,
  }));

  return (
    <Combobox
      label={label}
      hideLabel={hideLabel}
      placeholder={value ? `${value.key ? `${value.key} · ` : ""}${value.title}` : placeholder}
      value={value ? { id: value.id, label: value.title } : null}
      options={options}
      loading={tasks.isFetching}
      onQueryChange={(text) => {
        setQuery(text);
        onQueryChange?.(text);
      }}
      onChange={(option) => onChange(tasks.data?.find((task) => task.id === option?.id) ?? null)}
      emptyText={t("week.noTasks")}
      clearText={t("week.clearTask")}
    />
  );
}
