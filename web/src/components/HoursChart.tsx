import { formatDuration } from "@cronobit/shared";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { dayLabel } from "../lib/time";

interface Day {
  date: string;
  seconds: number;
}

function ChartTooltip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: ReadonlyArray<{ payload?: unknown }>;
}) {
  const { i18n } = useTranslation();
  const day = payload?.[0]?.payload as (Day & { hours: number }) | undefined;
  if (!active || !day) return null;
  return (
    <div className="rounded-md border border-border bg-surface px-3 py-2 text-[13px] shadow-md">
      <p className="text-text-muted first-letter:uppercase">{dayLabel(day.date, i18n.language)}</p>
      <p className="font-medium tabular-nums">{formatDuration(day.seconds)}</p>
    </div>
  );
}

/**
 * Hours per day: one series (no legend; the heading names it), thin columns with a rounded
 * data end, hairline grid, tooltip on hover and an equivalent table for screen readers.
 */
export function HoursChart({ days, title }: { days: Day[]; title: string }) {
  const { t, i18n } = useTranslation();
  const [table, setTable] = useState(false);
  const data = days.map((day) => ({ ...day, hours: Math.round((day.seconds / 3600) * 100) / 100 }));
  const short = data.length > 14;

  return (
    <figure className="flex flex-col gap-2">
      <figcaption className="flex items-center justify-between">
        <span className="text-[13px] font-medium text-text-muted">{title}</span>
        <button
          type="button"
          onClick={() => setTable((value) => !value)}
          aria-pressed={table}
          className="text-xs text-text-muted hover:text-text"
        >
          {table ? t("reports.chartView") : t("reports.tableView")}
        </button>
      </figcaption>
      {table ? (
        <table className="w-full text-[13px]">
          <tbody>
            {data.map((day) => (
              <tr key={day.date} className="border-b border-border">
                <td className="py-1.5 first-letter:uppercase">
                  {dayLabel(day.date, i18n.language)}
                </td>
                <td className="py-1.5 text-right tabular-nums">{formatDuration(day.seconds)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="h-56" role="img" aria-label={title}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={data}
              margin={{ top: 8, right: 0, bottom: 0, left: -12 }}
              barCategoryGap={2}
            >
              <CartesianGrid vertical={false} stroke="var(--color-border)" strokeWidth={1} />
              <XAxis
                dataKey="date"
                tickLine={false}
                axisLine={{ stroke: "var(--color-border)" }}
                tick={{ fill: "var(--color-text-muted)", fontSize: 12 }}
                tickFormatter={(value: string) =>
                  short
                    ? value.slice(8)
                    : (dayLabel(value, i18n.language, "short").split(",")[0] ?? value)
                }
                interval={short ? "preserveStartEnd" : 0}
              />
              <YAxis
                tickLine={false}
                axisLine={false}
                allowDecimals={false}
                tick={{ fill: "var(--color-text-muted)", fontSize: 12 }}
                tickFormatter={(value: number) => `${value}h`}
                width={44}
              />
              <Tooltip
                content={ChartTooltip}
                cursor={{ fill: "var(--color-surface-2)" }}
                isAnimationActive={false}
              />
              <Bar
                dataKey="hours"
                fill="var(--color-chart-1)"
                radius={[4, 4, 0, 0]}
                maxBarSize={24}
                isAnimationActive={false}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </figure>
  );
}
