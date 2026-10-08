import { addDays, formatDuration, groupByDay, unwrap } from "@cronobit/shared";
import { Button, EmptyState, Skeleton } from "@cronobit/ui";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { EntryRow } from "../components/EntryRow";
import { HoursChart } from "../components/HoursChart";
import { api, download } from "../lib/api";
import { isAtLeast, useMe } from "../lib/session";
import { bounds, dayLabel, monthOf, today, weekOf } from "../lib/time";

type Preset = "thisWeek" | "lastWeek" | "thisMonth" | "lastMonth" | "custom";
type GroupBy = "project" | "task" | "user" | "tag" | "day";

const selectClass = "h-10 rounded-md border border-border-strong bg-surface px-3 text-sm";

export function ReportsPage() {
  const { t, i18n } = useTranslation();
  const me = useMe();
  const tz = me.timezone;
  const manager = isAtLeast(me, "manager");
  const [preset, setPreset] = useState<Preset>("thisWeek");
  const [custom, setCustom] = useState(() => weekOf(today(tz)));
  const [groupBy, setGroupBy] = useState<GroupBy>("project");
  const [everyone, setEveryone] = useState(false);
  const [view, setView] = useState<"summary" | "detailed">("summary");

  const range = useMemo(() => {
    const now = today(tz);
    switch (preset) {
      case "thisWeek":
        return weekOf(now);
      case "lastWeek":
        return weekOf(addDays(weekOf(now).first, -7));
      case "thisMonth":
        return monthOf(now);
      case "lastMonth":
        return monthOf(now, -1);
      default:
        return custom;
    }
  }, [preset, custom, tz]);

  const scope = { from: range.first, to: range.last, tz, everyone: everyone || undefined };
  const summary = useQuery({
    queryKey: ["entries", "summary", scope, groupBy],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/reports/summary", {
          params: { query: { ...scope, group_by: groupBy } },
        }),
      ),
  });
  const instants = bounds(range.first, range.last, tz);
  const detailed = useQuery({
    queryKey: ["entries", "detailed", scope],
    enabled: view === "detailed",
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/time-entries", {
          params: {
            query: {
              from: instants.from,
              to: instants.to,
              everyone: everyone || undefined,
              limit: 200,
            },
          },
        }),
      ).items,
  });
  const members = useQuery({
    queryKey: ["members"],
    enabled: everyone,
    queryFn: async () => unwrap(await api.GET("/api/v1/members")),
  });
  const names = new Map((members.data ?? []).map((m) => [m.user_id, m.name]));

  const exportCsv = () => {
    const query = new URLSearchParams({ from: range.first, to: range.last, tz });
    if (everyone) query.set("everyone", "true");
    void download(
      `/api/v1/reports/export.csv?${query}`,
      `cronobit-${range.first}_${range.last}.csv`,
    );
  };

  const total = summary.data?.total_seconds ?? 0;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold tracking-[-0.01em]">{t("reports.title")}</h1>
        <Button
          variant="secondary"
          size="sm"
          icon={<Download aria-hidden className="size-4" />}
          onClick={exportCsv}
        >
          {t("reports.export")}
        </Button>
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1">
          <span className="text-[13px] font-medium">{t("reports.range")}</span>
          <select
            className={selectClass}
            value={preset}
            onChange={(e) => setPreset(e.target.value as Preset)}
          >
            {(["thisWeek", "lastWeek", "thisMonth", "lastMonth", "custom"] as const).map(
              (value) => (
                <option key={value} value={value}>
                  {t(`reports.${value}`)}
                </option>
              ),
            )}
          </select>
        </label>
        {preset === "custom" && (
          <>
            <label className="flex flex-col gap-1">
              <span className="text-[13px] font-medium">{t("reports.from")}</span>
              <input
                type="date"
                className={selectClass}
                value={custom.first}
                max={custom.last}
                onChange={(e) => setCustom({ ...custom, first: e.target.value })}
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="text-[13px] font-medium">{t("reports.to")}</span>
              <input
                type="date"
                className={selectClass}
                value={custom.last}
                min={custom.first}
                onChange={(e) => setCustom({ ...custom, last: e.target.value })}
              />
            </label>
          </>
        )}
        <label className="flex flex-col gap-1">
          <span className="text-[13px] font-medium">{t("reports.groupBy")}</span>
          <select
            className={selectClass}
            value={groupBy}
            onChange={(e) => setGroupBy(e.target.value as GroupBy)}
          >
            <option value="project">{t("reports.byProject")}</option>
            <option value="task">{t("reports.byTask")}</option>
            {manager && everyone && <option value="user">{t("reports.byUser")}</option>}
            <option value="tag">{t("reports.byTag")}</option>
            <option value="day">{t("reports.byDay")}</option>
          </select>
        </label>
        {manager && (
          <label className="flex flex-col gap-1">
            <span className="text-[13px] font-medium">{t("reports.who")}</span>
            <select
              className={selectClass}
              value={everyone ? "everyone" : "me"}
              onChange={(e) => {
                setEveryone(e.target.value === "everyone");
                if (e.target.value === "me" && groupBy === "user") setGroupBy("project");
              }}
            >
              <option value="me">{t("reports.me")}</option>
              <option value="everyone">{t("reports.everyone")}</option>
            </select>
          </label>
        )}
      </div>

      <div role="tablist" className="flex gap-4 border-b border-border">
        {(["summary", "detailed"] as const).map((id) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={view === id}
            onClick={() => setView(id)}
            className={`-mb-px border-b-2 pb-2 text-sm font-medium ${
              view === id
                ? "border-accent text-text"
                : "border-transparent text-text-muted hover:text-text"
            }`}
          >
            {t(`reports.${id}`)}
          </button>
        ))}
      </div>

      {summary.isPending ? (
        <div className="flex flex-col gap-3" aria-hidden>
          <Skeleton className="h-56 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      ) : summary.isError ? (
        <EmptyState
          title={t("common.error")}
          action={
            <Button size="sm" variant="secondary" onClick={() => void summary.refetch()}>
              {t("common.retry")}
            </Button>
          }
        />
      ) : total === 0 ? (
        <EmptyState title={t("reports.empty")} />
      ) : view === "summary" ? (
        <div className="flex flex-col gap-6">
          <p className="text-sm text-text-muted">
            {t("reports.total")}{" "}
            <b className="text-2xl font-semibold text-text tabular-nums">{formatDuration(total)}</b>
          </p>
          <HoursChart days={summary.data.days} title={t("reports.hoursPerDay")} />
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-[13px] text-text-muted">
                <th className="py-2 font-medium">
                  {t(`reports.by${groupBy[0]!.toUpperCase()}${groupBy.slice(1)}`)}
                </th>
                <th className="py-2 text-right font-medium">{t("reports.share")}</th>
                <th className="py-2 text-right font-medium">{t("reports.total")}</th>
              </tr>
            </thead>
            <tbody>
              {summary.data.rows.map((row) => {
                const share = Math.round((row.seconds / total) * 100);
                return (
                  <tr key={row.key ?? "none"} className="border-b border-border">
                    <td className="py-2.5">
                      <span className="flex items-center gap-2">
                        {row.color && (
                          <span
                            aria-hidden
                            className="size-2 shrink-0 rounded-full"
                            style={{ backgroundColor: row.color }}
                          />
                        )}
                        <span className="truncate">{row.label}</span>
                        <span className="hidden text-xs text-text-muted sm:inline">
                          {t("reports.entries", { count: row.entries })}
                        </span>
                      </span>
                    </td>
                    <td className="py-2.5 sm:w-40">
                      <span className="flex items-center justify-end gap-2">
                        <span
                          className="hidden h-1.5 w-20 overflow-hidden rounded-full bg-surface-2 sm:block"
                          aria-hidden
                        >
                          <span
                            className="block h-full rounded-full bg-chart-1"
                            style={{ width: `${share}%` }}
                          />
                        </span>
                        <span className="w-10 text-right text-text-muted tabular-nums">
                          {share}%
                        </span>
                      </span>
                    </td>
                    <td className="py-2.5 text-right tabular-nums">
                      {formatDuration(row.seconds)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : detailed.isPending ? (
        <Skeleton className="h-40 w-full" />
      ) : (
        groupByDay(detailed.data ?? [], tz).map((day) => (
          <section key={day.date}>
            <h2 className="flex justify-between border-b border-border pb-1.5 text-[13px] font-medium text-text-muted">
              <span className="first-letter:uppercase">{dayLabel(day.date, i18n.language)}</span>
              <span className="tabular-nums">{formatDuration(day.seconds)}</span>
            </h2>
            <ul>
              {day.entries.map((entry) => (
                <EntryRow
                  key={entry.id}
                  entry={entry}
                  timezone={tz}
                  person={everyone ? names.get(entry.user_id) : undefined}
                  readOnly={entry.user_id !== me.id}
                />
              ))}
            </ul>
          </section>
        ))
      )}
    </div>
  );
}
