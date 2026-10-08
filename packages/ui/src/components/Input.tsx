import { type InputHTMLAttributes, useId } from "react";

import { cx } from "../cx";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  /** Visually hide the label (it stays available to screen readers). */
  hideLabel?: boolean;
  hint?: string;
  error?: string;
}

export function Input({ label, hideLabel, hint, error, className, id, ...props }: InputProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const describedBy = error ? `${inputId}-error` : hint ? `${inputId}-hint` : undefined;

  return (
    <div className={cx("flex flex-col gap-1", className)}>
      <label htmlFor={inputId} className={cx("text-[13px] font-medium", hideLabel && "sr-only")}>
        {label}
      </label>
      <input
        id={inputId}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={cx(
          "h-10 rounded-md border bg-surface px-3 text-sm text-text placeholder:text-text-muted",
          "transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-focus",
          error ? "border-danger" : "border-border-strong",
        )}
        {...props}
      />
      {error ? (
        <p id={`${inputId}-error`} className="text-xs text-danger">
          {error}
        </p>
      ) : hint ? (
        <p id={`${inputId}-hint`} className="text-xs text-text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
