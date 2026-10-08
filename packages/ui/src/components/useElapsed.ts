import { elapsedSeconds } from "@cronobit/shared";
import { useEffect, useState } from "react";

/** Seconds since `startedAt`, recomputed every second from the stored start time. */
export function useElapsed(startedAt: string | null | undefined): number {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!startedAt) return;
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [startedAt]);

  return startedAt ? elapsedSeconds(startedAt, now) : 0;
}
