import type { ReactNode } from "react";

import { cx } from "../cx";
import { DurationText } from "./DurationText";
import { useElapsed } from "./useElapsed";

export interface TimerReadoutProps {
  /** ISO UTC start of the running entry, or null when no timer runs. */
  startedAt: string | null;
  labels: { running: string; idle: string };
  /** Task line shown under the label while running (e.g. "PAY-482 · Validar webhook"). */
  task?: ReactNode;
  /** Secondary line under the clock (project, start time). */
  meta?: ReactNode;
  className?: string;
}

/** Live duration derived from `startedAt` (never stored), with the running state in amber. */
export function TimerReadout({ startedAt, labels, task, meta, className }: TimerReadoutProps) {
  const running = Boolean(startedAt);
  const seconds = useElapsed(startedAt);

  return (
    <div className={cx("flex flex-col", className)}>
      <span
        className={cx(
          "inline-flex items-center gap-1.5 text-xs font-medium",
          running ? "text-progress-text" : "text-text-muted",
        )}
      >
        {running && <span aria-hidden className="size-[7px] rounded-full bg-progress" />}
        {running ? labels.running : labels.idle}
      </span>
      {running && task && <span className="mt-0.5 text-[15px] font-medium">{task}</span>}
      <DurationText
        seconds={seconds}
        className={cx(
          "mt-1.5 text-[44px] leading-[1.1] font-medium tracking-[-0.02em]",
          !running && "text-text-muted",
        )}
      />
      {running && meta && <span className="mt-0.5 text-[13px] text-text-muted">{meta}</span>}
    </div>
  );
}
