import { addDays, formatDuration, localDate, unwrap } from "@cronobit/shared";
import { Button, EmptyState, Skeleton } from "@cronobit/ui";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { EntryForm } from "../components/EntryForm";
import { EntryRow } from "../components/EntryRow";
import { api } from "../lib/api";
import { useMe } from "../lib/session";
import { bounds, dayLabel, today, weekOf } from "../lib/time";

export function WeekPage() {
  const { t, i18n } = useTranslation();
  const me = useMe();
  const tz = me.timezone;
  const [anchor, setAnchor] = useState(() => today(tz));
  const [adding, setAdding] = useState(false);
  const week = weekOf(anchor);
  const range = bounds(week.first, week.last, tz);

  const entries = useQuery({
    queryKey: ["entries", "week", week.first, tz],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/time-entries", {
          params: { query: { from: range.from, to: range.to, limit: 200 } },
        }),
      ).items,
  });

  const days = Array.from({ length: 7 }, (_, index) => addDays(week.first, index))
    .map((day) => {
      const items = (entries.data ?? []).filter((e) => localDate(e.started_at, tz) === day);
      return { day, items, seconds: items.reduce((sum, e) => sum + e.duration_seconds, 0) };
    })
    .reverse()
    .filter((day) => day.items.length > 0);
  const total = days.reduce((sum, day) => sum + day.seconds, 0);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h1 className="text-2xl font-semibold tracking-[-0.01em]">{t("week.title")}</h1>
          <span className="ml-2 text-text-muted">
            {dayLabel(week.first, i18n.language, "short")} –{" "}
            {dayLabel(week.last, i18n.language, "short")}
          </span>
        </div>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label={t("week.previous")}
            onClick={() => setAnchor(addDays(week.first, -7))}
          >
            <ChevronLeft aria-hidden className="size-4" />
          </Button>
          <Button variant="secondary" size="sm" onClick={() => setAnchor(today(tz))}>
            {t("week.today")}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            aria-label={t("week.next")}
            onClick={() => setAnchor(addDays(week.first, 7))}
          >
            <ChevronRight aria-hidden className="size-4" />
          </Button>
          <Button
            size="sm"
            className="ml-2"
            icon={<Plus aria-hidden className="size-4" />}
            onClick={() => setAdding(true)}
          >
            {t("week.add")}
          </Button>
        </div>
      </div>

      {adding && (
        <EntryForm timezone={tz} defaultDate={today(tz)} onDone={() => setAdding(false)} />
      )}

      <p className="text-sm text-text-muted">
        {t("week.total")}{" "}
        <b className="font-semibold text-text tabular-nums">{formatDuration(total)}</b>
      </p>

      {entries.isPending ? (
        <div className="flex flex-col gap-3" aria-hidden>
          <Skeleton className="h-4 w-40" />
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-full" />
        </div>
      ) : entries.isError ? (
        <EmptyState
          title={t("common.error")}
          action={
            <Button size="sm" variant="secondary" onClick={() => void entries.refetch()}>
              {t("common.retry")}
            </Button>
          }
        />
      ) : days.length === 0 ? (
        <EmptyState title={t("week.empty")} description={t("week.emptyHint")} />
      ) : (
        days.map((day) => (
          <section key={day.day}>
            <h2 className="flex justify-between border-b border-border pb-1.5 text-[13px] font-medium text-text-muted">
              <span className="first-letter:uppercase">{dayLabel(day.day, i18n.language)}</span>
              <span className="tabular-nums">{formatDuration(day.seconds)}</span>
            </h2>
            <ul>
              {day.items.map((entry) => (
                <EntryRow key={entry.id} entry={entry} timezone={tz} />
              ))}
            </ul>
          </section>
        ))
      )}
    </div>
  );
}
