import type { ReactNode } from "react";

import { cx } from "../cx";

export interface EmptyStateProps {
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}

/** Explains what goes here and how to start; never just "nothing here". */
export function EmptyState({ title, description, action, className }: EmptyStateProps) {
  return (
    <div className={cx("flex flex-col items-start gap-1 py-6", className)}>
      <p className="text-sm font-medium">{title}</p>
      {description && <p className="text-[13px] text-text-muted">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
