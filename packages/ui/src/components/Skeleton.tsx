import { cx } from "../cx";

/** Loading placeholder with the shape of the content it replaces. */
export function Skeleton({ className }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={cx(
        "block animate-pulse rounded-sm bg-surface-2 motion-reduce:animate-none",
        className,
      )}
    />
  );
}
