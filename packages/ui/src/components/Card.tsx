import type { HTMLAttributes } from "react";

import { cx } from "../cx";

/**
 * Bordered container for content that is genuinely separate (a dialog body, a settings group).
 * Lists and screen sections use hairline dividers instead; never nest cards.
 */
export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cx("rounded-lg border border-border bg-surface p-4", className)} {...props} />
  );
}
