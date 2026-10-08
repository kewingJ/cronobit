import { ChevronDown, LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export interface StatusTransition {
  id: string;
  name: string;
  to_status: string;
}

export interface IssueStatusMenuLabels {
  change: string;
  unknown: string;
  loading: string;
  none: string;
  unreachable: string;
}

export interface IssueStatusMenuProps {
  status: string | null;
  labels: IssueStatusMenuLabels;
  /** Moves allowed now by the issue's own workflow (fetched when the menu opens). */
  loadTransitions: () => Promise<StatusTransition[]>;
  onMove: (transition: StatusTransition) => Promise<void>;
}

/** A Jira issue's status as a small menu of the transitions its workflow allows. */
export function IssueStatusMenu({ status, labels, loadTransitions, onMove }: IssueStatusMenuProps) {
  const [open, setOpen] = useState(false);
  const [transitions, setTransitions] = useState<StatusTransition[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);

  const toggle = async () => {
    if (open) {
      setOpen(false);
      return;
    }
    setOpen(true);
    setError(null);
    setTransitions(null);
    try {
      setTransitions(await loadTransitions());
    } catch (exc) {
      setError(exc instanceof Error && exc.message ? exc.message : labels.unreachable);
    }
  };

  const move = async (transition: StatusTransition) => {
    setBusy(true);
    setError(null);
    try {
      await onMove(transition);
      setOpen(false);
    } catch (exc) {
      setError(exc instanceof Error && exc.message ? exc.message : labels.unreachable);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div ref={root} className="relative inline-flex">
      <button
        type="button"
        onClick={() => void toggle()}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={labels.change}
        className="inline-flex items-center gap-0.5 rounded-sm text-xs text-text-muted hover:bg-surface-2 hover:text-text"
      >
        {busy && <LoaderCircle aria-hidden className="size-3 animate-spin" />}
        {status ?? labels.unknown}
        <ChevronDown aria-hidden className="size-3" />
      </button>
      {open && (
        <div
          role="menu"
          className="absolute top-full left-0 z-20 mt-1 min-w-44 rounded-md border border-border bg-surface py-1 shadow-md"
        >
          {error && <p className="px-3 py-2 text-xs text-danger">{error}</p>}
          {!error && transitions === null && (
            <p className="px-3 py-2 text-xs text-text-muted">{labels.loading}</p>
          )}
          {transitions?.length === 0 && (
            <p className="px-3 py-2 text-xs text-text-muted">{labels.none}</p>
          )}
          {transitions?.map((transition) => (
            <button
              key={transition.id}
              type="button"
              role="menuitem"
              disabled={busy}
              onClick={() => void move(transition)}
              className="flex w-full items-center justify-between gap-3 px-3 py-1.5 text-left text-[13px] hover:bg-surface-2"
            >
              {transition.to_status}
              {transition.name !== transition.to_status && (
                <span className="text-xs text-text-muted">{transition.name}</span>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
