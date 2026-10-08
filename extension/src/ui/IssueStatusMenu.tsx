import { unwrap } from "@cronobit/shared";
import { IssueStatusMenu as Menu } from "@cronobit/ui";
import { useTranslation } from "react-i18next";

import { errorText } from "../lib/error-text";
import { send } from "../lib/messages";
import { pageApi } from "./pageApi";

/** The shared status menu wired to the API (changes are made with the person's account). */
export function IssueStatusMenu({ issueKey, status }: { issueKey: string; status: string | null }) {
  const { t } = useTranslation();

  const call = async <T,>(request: () => Promise<T>): Promise<T> => {
    try {
      return await request();
    } catch (exc) {
      throw new Error(errorText(exc, t("issueStatus.unreachable")), { cause: exc });
    }
  };

  return (
    <Menu
      status={status}
      labels={{
        change: t("issueStatus.change", { key: issueKey, status: status ?? "" }),
        unknown: t("issueStatus.unknown"),
        loading: t("issueStatus.loading"),
        none: t("issueStatus.none"),
        unreachable: t("issueStatus.unreachable"),
      }}
      loadTransitions={() =>
        call(async () => {
          const api = await pageApi();
          return unwrap(
            await api.GET("/api/v1/jira/issues/{key}/transitions", {
              params: { path: { key: issueKey } },
            }),
          );
        })
      }
      onMove={(transition) =>
        call(async () => {
          const api = await pageApi();
          unwrap(
            await api.POST("/api/v1/jira/issues/{key}/transitions", {
              params: { path: { key: issueKey } },
              body: { transition_id: transition.id },
            }),
          );
          await send({ type: "SYNC_NOW" });
        })
      }
    />
  );
}
