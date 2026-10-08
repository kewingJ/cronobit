import { Button, EmptyState } from "@cronobit/ui";
import { useTranslation } from "react-i18next";

import { openOnboarding } from "../lib/navigation";

/** Shown instead of the timer until a server is connected and the person is signed in. */
export function ConnectPrompt({ sessionExpired = false }: { sessionExpired?: boolean }) {
  const { t } = useTranslation();
  return (
    <EmptyState
      title={sessionExpired ? t("status.sessionExpired") : t("connect.title")}
      description={sessionExpired ? undefined : t("connect.description")}
      action={
        <Button size="sm" onClick={openOnboarding}>
          {sessionExpired ? t("status.signInAgain") : t("connect.action")}
        </Button>
      }
    />
  );
}
