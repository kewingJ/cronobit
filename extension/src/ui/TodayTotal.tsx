import { formatDuration } from "@cronobit/shared";
import { useTranslation } from "react-i18next";

import { useNowMs } from "../hooks/useNowMs";
import type { LocalEntry } from "../lib/storage";
import { totalSeconds } from "../lib/timer-state";

export function TodayTotal({ entries }: { entries: LocalEntry[] }) {
  const { t } = useTranslation();
  const nowMs = useNowMs(entries.some((entry) => !entry.ended_at));
  return (
    <span className="text-[13px] text-text-muted">
      {t("today.total")}{" "}
      <b className="font-semibold text-text tabular-nums">
        {formatDuration(totalSeconds(entries, nowMs))}
      </b>
    </span>
  );
}
