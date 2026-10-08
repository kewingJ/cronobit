import { ApiError, type Schemas, unwrap } from "@cronobit/shared";
import { Badge, Button, Input } from "@cronobit/ui";
import { CircleAlert, CircleCheck } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { jiraTaskSyncItem } from "../../src/lib/storage";
import { pageApi } from "../../src/ui/pageApi";

const TOKEN_HELP_URL = "https://id.atlassian.com/manage-profile/security/api-tokens";

type Connection = Schemas["ConnectionOut"];

async function fetchConnection(): Promise<Connection | null> {
  try {
    const api = await pageApi();
    return unwrap(await api.GET("/api/v1/jira/connections"))[0] ?? null;
  } catch {
    return null;
  }
}

/** Each person connects their own Jira account; worklogs are sent under their name. */
export function JiraSection({ email }: { email: string }) {
  const { t } = useTranslation();
  const [connection, setConnection] = useState<Connection | null | undefined>(undefined);
  const [site, setSite] = useState("");
  const [jiraEmail, setJiraEmail] = useState(email);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [autoStart, setAutoStart] = useState(false);

  const load = async () => setConnection(await fetchConnection());

  useEffect(() => {
    let active = true;
    void fetchConnection().then((value) => active && setConnection(value));
    void pageApi()
      .then(async (api) => unwrap(await api.GET("/api/v1/me")))
      .then((me) => active && setAutoStart(me.jira_auto_in_progress))
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  const errorText = (exc: unknown) => {
    if (exc instanceof ApiError) {
      if (exc.code === "validation_failed") return t("jiraSettings.rejected");
      if (exc.code === "jira_reauth_required") return t("jiraSettings.reauth");
      if (exc.code === "too_many_requests") return t("jiraSettings.rateLimited");
      if (exc.code === "service_unavailable") return t("errors.service_unavailable");
    }
    return t("jiraSettings.unreachable");
  };

  const run = async (name: string, action: () => Promise<string | null>) => {
    setBusy(name);
    setMessage(null);
    try {
      const text = await action();
      if (text) setMessage({ tone: "success", text });
    } catch (exc) {
      setMessage({ tone: "danger", text: errorText(exc) });
      await load();
    } finally {
      setBusy(null);
    }
  };

  const connect = (event: FormEvent) => {
    event.preventDefault();
    void run("connect", async () => {
      const api = await pageApi();
      const created = unwrap(
        await api.POST("/api/v1/jira/connections", {
          body: { site_url: site, email: jiraEmail, api_token: token },
        }),
      );
      setToken("");
      setConnection(created);
      await jiraTaskSyncItem.setValue({ lastAt: null, connected: true });
      return t("jiraSettings.connectedAs", { name: created.account_name, site: created.site_url });
    });
  };

  const test = () =>
    run("test", async () => {
      const api = await pageApi();
      setConnection(unwrap(await api.GET("/api/v1/jira/connections/test")));
      return t("jiraSettings.testOk");
    });

  const importIssues = () =>
    run("import", async () => {
      const api = await pageApi();
      const result = unwrap(await api.POST("/api/v1/jira/import-my-issues"));
      return t("jiraSettings.imported", { created: result.created, updated: result.updated });
    });

  const disconnect = () =>
    run("disconnect", async () => {
      if (!connection) return null;
      const api = await pageApi();
      unwrap(
        await api.DELETE("/api/v1/jira/connections/{connection_id}", {
          params: { path: { connection_id: connection.id } },
        }),
      );
      setConnection(null);
      // Stops the automatic import; the task picker hides Jira tasks from now on.
      await jiraTaskSyncItem.setValue({ lastAt: Date.now(), connected: false });
      return null;
    });

  const changeAutoStart = (value: boolean) => {
    setAutoStart(value);
    void run("auto", async () => {
      const api = await pageApi();
      unwrap(await api.PATCH("/api/v1/me", { body: { jira_auto_in_progress: value } }));
      return null;
    });
  };

  if (connection === undefined) return null;

  return (
    <div className="flex flex-col gap-3">
      {connection ? (
        <>
          <p>
            {t("jiraSettings.connectedAs", {
              name: connection.account_name,
              site: connection.site_url,
            })}
          </p>
          {connection.status !== "active" && (
            <Badge tone="danger" icon={<CircleAlert aria-hidden className="size-4" />}>
              <span className="text-[13px]">{t("jiraSettings.reauth")}</span>
            </Badge>
          )}
          <label className="flex items-start gap-2">
            <input
              type="checkbox"
              checked={autoStart}
              onChange={(event) => changeAutoStart(event.target.checked)}
              className="mt-1 accent-accent"
            />
            <span>
              <span className="font-medium">{t("jiraSettings.autoStart")}</span>
              <span className="block text-[13px] text-text-muted">
                {t("jiraSettings.autoStartHint")}
              </span>
            </span>
          </label>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => void importIssues()} loading={busy === "import"}>
              {t("jiraSettings.import")}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => void test()}
              loading={busy === "test"}
            >
              {t("jiraSettings.test")}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => void disconnect()}
              loading={busy === "disconnect"}
            >
              {t("jiraSettings.disconnect")}
            </Button>
          </div>
        </>
      ) : (
        <form onSubmit={connect} className="flex flex-col gap-3">
          <p className="text-[13px] text-text-muted">{t("jiraSettings.intro")}</p>
          <Input
            label={t("jiraSettings.site")}
            placeholder={t("jiraSettings.sitePlaceholder")}
            value={site}
            onChange={(event) => setSite(event.target.value)}
            required
          />
          <Input
            label={t("jiraSettings.email")}
            type="email"
            value={jiraEmail}
            onChange={(event) => setJiraEmail(event.target.value)}
            required
          />
          <Input
            label={t("jiraSettings.token")}
            type="password"
            autoComplete="off"
            value={token}
            onChange={(event) => setToken(event.target.value)}
            hint={t("jiraSettings.tokenHint")}
            required
          />
          <a
            href={TOKEN_HELP_URL}
            target="_blank"
            rel="noreferrer"
            className="self-start text-[13px] font-medium text-accent hover:underline"
          >
            {t("jiraSettings.createToken")}
          </a>
          <Button type="submit" className="self-start" loading={busy === "connect"}>
            {t("jiraSettings.connect")}
          </Button>
        </form>
      )}
      {message && (
        <Badge
          tone={message.tone}
          icon={
            message.tone === "success" ? (
              <CircleCheck aria-hidden className="size-4" />
            ) : (
              <CircleAlert aria-hidden className="size-4 shrink-0" />
            )
          }
        >
          <span role={message.tone === "danger" ? "alert" : "status"} className="text-[13px]">
            {message.text}
          </span>
        </Badge>
      )}
    </div>
  );
}
