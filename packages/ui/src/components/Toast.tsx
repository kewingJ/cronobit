import { CircleAlert, CircleCheck } from "lucide-react";

import { cx } from "../cx";

export interface ToastProps {
  tone?: "success" | "danger";
  message: string;
  onDismiss?: () => void;
  dismissLabel?: string;
  className?: string;
}

/** Short status message, announced politely to screen readers. */
export function Toast({
  tone = "success",
  message,
  onDismiss,
  dismissLabel,
  className,
}: ToastProps) {
  const Icon = tone === "success" ? CircleCheck : CircleAlert;
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={cx(
        "flex items-start gap-2 rounded-md border border-border bg-surface px-3 py-2 text-[13px] shadow-md",
        className,
      )}
    >
      <Icon
        aria-hidden
        className={cx(
          "mt-0.5 size-4 shrink-0",
          tone === "success" ? "text-success" : "text-danger",
        )}
      />
      <span className="flex-1">{message}</span>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="text-xs font-medium text-accent hover:underline"
        >
          {dismissLabel}
        </button>
      )}
    </div>
  );
}
