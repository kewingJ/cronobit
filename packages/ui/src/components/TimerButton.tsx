import { LoaderCircle, Play, Square } from "lucide-react";

import { cx } from "../cx";

export type TimerState = "idle" | "running" | "syncing";

export interface TimerButtonLabels {
  start: string;
  stop: string;
  syncing: string;
}

export interface TimerButtonProps {
  state: TimerState;
  labels: TimerButtonLabels;
  onClick: () => void;
  className?: string;
}

/** The single main action of the popup and side panel: start or stop. */
export function TimerButton({ state, labels, onClick, className }: TimerButtonProps) {
  const running = state === "running";
  const label = state === "syncing" ? labels.syncing : running ? labels.stop : labels.start;
  const Icon = state === "syncing" ? LoaderCircle : running ? Square : Play;

  return (
    <button
      type="button"
      onClick={onClick}
      disabled={state === "syncing"}
      aria-pressed={running}
      className={cx(
        "inline-flex h-11 w-full items-center justify-center gap-2 rounded-md",
        "bg-accent text-[15px] font-semibold text-accent-contrast hover:bg-accent-hover",
        "transition-colors duration-150 ease-out disabled:cursor-progress disabled:opacity-70",
        className,
      )}
    >
      <Icon
        aria-hidden
        className={cx("size-4", state === "syncing" ? "animate-spin" : "fill-current")}
      />
      {label}
    </button>
  );
}
