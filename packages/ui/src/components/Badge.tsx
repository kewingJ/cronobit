import { CircleAlert, CircleCheck, CircleDashed, Clock, LoaderCircle } from "lucide-react";
import type { HTMLAttributes, ReactNode } from "react";

import { cx } from "../cx";

export type BadgeTone = "neutral" | "accent" | "progress" | "success" | "warning" | "danger";

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
  icon?: ReactNode;
}

const tones: Record<BadgeTone, string> = {
  neutral: "text-text-muted",
  accent: "text-accent",
  progress: "text-progress-text",
  success: "text-success",
  warning: "text-warning",
  danger: "text-danger",
};

/** Quiet inline status: colored text plus an icon, no pill. Color never travels alone. */
export function Badge({ tone = "neutral", icon, className, children, ...props }: BadgeProps) {
  return (
    <span
      className={cx("inline-flex items-center gap-1 text-xs font-medium", tones[tone], className)}
      {...props}
    >
      {icon}
      {children}
    </span>
  );
}

export type SyncStatus = "none" | "pending" | "queued" | "synced" | "error" | "skipped";

export interface SyncBadgeProps {
  status: SyncStatus;
  labels: Record<SyncStatus, string>;
  className?: string;
}

const iconClass = "size-3.5 shrink-0";

const syncAppearance: Record<SyncStatus, { tone: BadgeTone; icon: ReactNode }> = {
  none: { tone: "neutral", icon: <CircleDashed aria-hidden className={iconClass} /> },
  pending: { tone: "warning", icon: <Clock aria-hidden className={iconClass} /> },
  queued: {
    tone: "neutral",
    icon: (
      <LoaderCircle
        aria-hidden
        className={`${iconClass} animate-spin motion-reduce:animate-none`}
      />
    ),
  },
  synced: { tone: "success", icon: <CircleCheck aria-hidden className={iconClass} /> },
  error: { tone: "danger", icon: <CircleAlert aria-hidden className={iconClass} /> },
  skipped: { tone: "neutral", icon: <CircleDashed aria-hidden className={iconClass} /> },
};

/** Jira sync state of an entry: pending (amber), sent (green), error (red). */
export function SyncBadge({ status, labels, className }: SyncBadgeProps) {
  const { tone, icon } = syncAppearance[status];
  return (
    <Badge tone={tone} icon={icon} className={className} data-status={status}>
      {labels[status]}
    </Badge>
  );
}
