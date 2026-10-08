import { elapsedSeconds, formatDuration } from "@cronobit/shared";

export type ButtonMode = "signed-out" | "idle" | "running-here";

export function buttonMode(
  issueKey: string,
  signedIn: boolean,
  current: {
    id: string;
    description: string;
    started_at: string;
    task?: { key: string | null } | null;
  } | null,
  issueKeys: Record<string, string>,
): ButtonMode {
  if (!signedIn) return "signed-out";
  if (!current) return "idle";
  const runningKey = current.task?.key ?? issueKeys[current.id];
  const runsHere =
    runningKey === issueKey ||
    (!runningKey && current.description.toUpperCase().startsWith(issueKey));
  return runsHere ? "running-here" : "idle";
}

export function elapsedLabel(startedAt: string, nowMs: number): string {
  return formatDuration(elapsedSeconds(startedAt, nowMs));
}
