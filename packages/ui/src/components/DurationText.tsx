import { formatDuration } from "@cronobit/shared";
import type { HTMLAttributes } from "react";

import { cx } from "../cx";

export interface DurationTextProps extends HTMLAttributes<HTMLElement> {
  seconds: number;
}

/** `h:mm:ss` with tabular figures so digits never shift. Never announced every second. */
export function DurationText({ seconds, className, ...props }: DurationTextProps) {
  const safe = Math.max(0, Math.floor(seconds));
  return (
    <time
      dateTime={`PT${safe}S`}
      aria-live="off"
      className={cx("tabular-nums", className)}
      {...props}
    >
      {formatDuration(safe)}
    </time>
  );
}
