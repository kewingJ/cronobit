/** Seconds elapsed since `startedAt` (ISO 8601 UTC). Never negative. */
export function elapsedSeconds(startedAt: string, now: number = Date.now()): number {
  const started = Date.parse(startedAt);
  if (Number.isNaN(started)) {
    throw new RangeError(`Invalid ISO date: ${startedAt}`);
  }
  return Math.max(0, Math.floor((now - started) / 1000));
}

/** `h:mm:ss` with hours unbounded (e.g. `0:05:09`, `27:00:00`). */
export function formatDuration(totalSeconds: number): string {
  const seconds = Math.max(0, Math.floor(totalSeconds));
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  return `${h}:${pad(m)}:${pad(s)}`;
}

/**
 * Toolbar badge (fits 4 characters): minutes first so it is clearly moving — `0m`, `25m`,
 * then `1:25` from one hour, `12h` from ten hours and `99h+` beyond.
 */
export function formatBadgeDuration(totalSeconds: number): string {
  const minutes = Math.floor(Math.max(0, totalSeconds) / 60);
  const h = Math.floor(minutes / 60);
  if (h >= 100) return "99h+";
  if (h >= 10) return `${h}h`;
  if (h >= 1) return `${h}:${pad(minutes % 60)}`;
  return `${minutes}m`;
}

function pad(value: number): string {
  return value.toString().padStart(2, "0");
}
