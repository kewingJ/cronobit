import { addDays, localDate, weekStart, zonedToUtc } from "@cronobit/shared";

export function today(timezone: string): string {
  return localDate(new Date(), timezone);
}

/** UTC bounds of local days [first, last] in a time zone. */
export function bounds(
  first: string,
  last: string,
  timezone: string,
): { from: string; to: string } {
  return {
    from: zonedToUtc(first, "00:00", timezone).toISOString(),
    to: zonedToUtc(addDays(last, 1), "00:00", timezone).toISOString(),
  };
}

export function weekOf(day: string): { first: string; last: string } {
  const first = weekStart(day);
  return { first, last: addDays(first, 6) };
}

export function monthOf(day: string, offset = 0): { first: string; last: string } {
  const [year, month] = day.split("-").map(Number) as [number, number];
  const start = new Date(Date.UTC(year, month - 1 + offset, 1));
  const end = new Date(Date.UTC(year, month + offset, 0));
  return { first: start.toISOString().slice(0, 10), last: end.toISOString().slice(0, 10) };
}

export function dayLabel(day: string, locale: string, style: "long" | "short" = "long"): string {
  return new Intl.DateTimeFormat(locale, {
    weekday: style,
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(new Date(`${day}T12:00:00Z`));
}
