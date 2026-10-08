import { unwrap } from "@cronobit/shared";
import { IssueStatusMenu } from "@cronobit/ui";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api, errorMessage } from "../lib/api";

/** Jira status of an issue with the moves its workflow allows (made with the person's account). */
export function StatusMenu({ issueKey, status }: { issueKey: string; status: string | null }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const wrap = async <T,>(request: () => Promise<T>) => {
    try {
      return await request();
    } catch (exc) {
      throw new Error(errorMessage(exc, t("issueStatus.unreachable")), { cause: exc });
    }
  };
  return (
    <IssueStatusMenu
      status={status}
      labels={{
        change: t("issueStatus.change", { key: issueKey }),
        unknown: t("issueStatus.unknown"),
        loading: t("issueStatus.loading"),
        none: t("issueStatus.none"),
        unreachable: t("issueStatus.unreachable"),
      }}
      loadTransitions={() =>
        wrap(async () =>
          unwrap(
            await api.GET("/api/v1/jira/issues/{key}/transitions", {
              params: { path: { key: issueKey } },
            }),
          ),
        )
      }
      onMove={(transition) =>
        wrap(async () => {
          unwrap(
            await api.POST("/api/v1/jira/issues/{key}/transitions", {
              params: { path: { key: issueKey } },
              body: { transition_id: transition.id },
            }),
          );
          await queryClient.invalidateQueries({ queryKey: ["entries"] });
        })
      }
    />
  );
}
