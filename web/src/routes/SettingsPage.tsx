import { ApiError, type Schemas, unwrap } from "@cronobit/shared";
import { Badge, Button, Input, Skeleton } from "@cronobit/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleAlert, CircleCheck } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, errorMessage } from "../lib/api";
import { useMe, useSession } from "../lib/session";

const TOKEN_HELP_URL = "https://id.atlassian.com/manage-profile/security/api-tokens";
const selectClass = "h-10 rounded-md border border-border-strong bg-surface px-3 text-sm";

type Message = { tone: "success" | "danger"; text: string } | null;

function Notice({ message }: { message: Message }) {
  if (!message) return null;
  return (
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
  );
}

function timezones(current: string): string[] {
  const all =
    typeof Intl.supportedValuesOf === "function" ? Intl.supportedValuesOf("timeZone") : [];
  return all.includes(current) ? all : [current, ...all];
}

function ProfileSection() {
  const { t } = useTranslation();
  const me = useMe();
  const { reloadMe } = useSession();
  const [name, setName] = useState(me.name);
  const [timezone, setTimezone] = useState(me.timezone);
  const [locale, setLocale] = useState(me.locale);
  const [theme, setTheme] = useState(me.theme);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message>(null);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      unwrap(
        await api.PATCH("/api/v1/me", {
          body: {
            name: name.trim(),
            timezone,
            locale: locale as "es" | "en",
            theme: theme as "system" | "light" | "dark",
          },
        }),
      );
      await reloadMe();
      setMessage({ tone: "success", text: t("common.saved") });
    } catch (exc) {
      setMessage({
        tone: "danger",
        text: errorMessage(exc, t("common.error")),
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={(event) => void save(event)} className="flex max-w-md flex-col gap-4">
      <h2 className="text-base font-semibold">{t("settings.profile")}</h2>
      <Input
        label={t("settings.name")}
        required
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
      <label className="flex flex-col gap-1">
        <span className="text-[13px] font-medium">{t("settings.timezone")}</span>
        <select
          className={selectClass}
          value={timezone}
          onChange={(e) => setTimezone(e.target.value)}
        >
          {timezones(me.timezone).map((zone) => (
            <option key={zone} value={zone}>
              {zone.replaceAll("_", " ")}
            </option>
          ))}
        </select>
      </label>
      <div className="flex flex-wrap gap-4">
        <label className="flex flex-col gap-1">
          <span className="text-[13px] font-medium">{t("settings.language")}</span>
          <select
            className={selectClass}
            value={locale}
            onChange={(e) => setLocale(e.target.value)}
          >
            <option value="es">Español</option>
            <option value="en">English</option>
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[13px] font-medium">{t("settings.theme")}</span>
          <select className={selectClass} value={theme} onChange={(e) => setTheme(e.target.value)}>
            <option value="system">{t("settings.themeSystem")}</option>
            <option value="light">{t("settings.themeLight")}</option>
            <option value="dark">{t("settings.themeDark")}</option>
          </select>
        </label>
      </div>
      <Button type="submit" className="self-start" loading={busy}>
        {t("common.save")}
      </Button>
      <Notice message={message} />
    </form>
  );
}

/** Each person connects their own Jira account; worklogs are sent under their name. */
function JiraSection() {
  const { t } = useTranslation();
  const me = useMe();
  const { reloadMe } = useSession();
  const queryClient = useQueryClient();
  const [site, setSite] = useState("");
  const [jiraEmail, setJiraEmail] = useState(me.email);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<Message>(null);

  const connections = useQuery({
    queryKey: ["jira-connections"],
    queryFn: async () => unwrap(await api.GET("/api/v1/jira/connections")),
  });
  const connection: Schemas["ConnectionOut"] | null = connections.data?.[0] ?? null;

  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["jira-connections"] }),
      // Jira tasks appear or disappear from the pickers with the connection.
      queryClient.invalidateQueries({ queryKey: ["tasks"] }),
    ]);

  const errorText = (exc: unknown) => {
    if (exc instanceof ApiError) {
      if (exc.code === "validation_failed") return t("settings.rejected");
      if (exc.code === "jira_reauth_required") return t("settings.reauth");
      if (exc.code === "too_many_requests") return t("settings.rateLimited");
      if (exc.code === "service_unavailable") return t("errors.service_unavailable");
    }
    return t("settings.unreachable");
  };

  const run = async (name: string, action: () => Promise<string | null>) => {
    setBusy(name);
    setMessage(null);
    try {
      const text = await action();
      if (text) setMessage({ tone: "success", text });
    } catch (exc) {
      setMessage({ tone: "danger", text: errorText(exc) });
    } finally {
      setBusy(null);
      await refresh();
    }
  };

  const connect = (event: FormEvent) => {
    event.preventDefault();
    void run("connect", async () => {
      const created = unwrap(
        await api.POST("/api/v1/jira/connections", {
          body: { site_url: site, email: jiraEmail, api_token: token },
        }),
      );
      setToken("");
      return t("settings.connectedAs", { name: created.account_name, site: created.site_url });
    });
  };

  const disconnect = () =>
    run("disconnect", async () => {
      if (!connection) return null;
      unwrap(
        await api.DELETE("/api/v1/jira/connections/{connection_id}", {
          params: { path: { connection_id: connection.id } },
        }),
      );
      return null;
    });

  const changeAutoStart = (value: boolean) =>
    run("auto", async () => {
      unwrap(await api.PATCH("/api/v1/me", { body: { jira_auto_in_progress: value } }));
      await reloadMe();
      return null;
    });

  return (
    <section className="flex max-w-md flex-col gap-4 border-t border-border pt-6">
      <h2 className="text-base font-semibold">{t("settings.jira")}</h2>
      {connections.isPending ? (
        <Skeleton className="h-20 w-full" />
      ) : connection ? (
        <>
          <p className="text-sm">
            {t("settings.connectedAs", {
              name: connection.account_name,
              site: connection.site_url,
            })}
          </p>
          {connection.status !== "active" && (
            <Notice message={{ tone: "danger", text: t("settings.reauth") }} />
          )}
          <label className="flex items-start gap-2">
            <input
              type="checkbox"
              checked={me.jira_auto_in_progress}
              disabled={busy === "auto"}
              onChange={(event) => void changeAutoStart(event.target.checked)}
              className="mt-1 size-4 accent-accent"
            />
            <span>
              <span className="text-sm font-medium">{t("settings.autoStart")}</span>
              <span className="block text-[13px] text-text-muted">
                {t("settings.autoStartHint")}
              </span>
            </span>
          </label>
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              loading={busy === "import"}
              onClick={() =>
                void run("import", async () => {
                  const result = unwrap(await api.POST("/api/v1/jira/import-my-issues"));
                  return t("settings.imported", {
                    created: result.created,
                    updated: result.updated,
                  });
                })
              }
            >
              {t("settings.import")}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              loading={busy === "test"}
              onClick={() =>
                void run("test", async () => {
                  unwrap(await api.GET("/api/v1/jira/connections/test"));
                  return t("settings.testOk");
                })
              }
            >
              {t("settings.test")}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              loading={busy === "disconnect"}
              onClick={() => void disconnect()}
            >
              {t("settings.disconnect")}
            </Button>
          </div>
        </>
      ) : (
        <form onSubmit={connect} className="flex flex-col gap-3">
          <p className="text-[13px] text-text-muted">{t("settings.jiraIntro")}</p>
          <Input
            label={t("settings.site")}
            placeholder={t("settings.sitePlaceholder")}
            value={site}
            onChange={(e) => setSite(e.target.value)}
            required
          />
          <Input
            label={t("settings.jiraEmail")}
            type="email"
            value={jiraEmail}
            onChange={(e) => setJiraEmail(e.target.value)}
            required
          />
          <Input
            label={t("settings.token")}
            type="password"
            autoComplete="off"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            hint={t("settings.tokenHint")}
            required
          />
          <a
            href={TOKEN_HELP_URL}
            target="_blank"
            rel="noreferrer"
            className="self-start text-[13px] font-medium text-accent hover:underline"
          >
            {t("settings.createToken")}
          </a>
          <Button type="submit" className="self-start" loading={busy === "connect"}>
            {t("settings.connect")}
          </Button>
        </form>
      )}
      <Notice message={message} />
    </section>
  );
}

export function SettingsPage() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-8">
      <h1 className="text-2xl font-semibold tracking-[-0.01em]">{t("settings.title")}</h1>
      <ProfileSection />
      <JiraSection />
    </div>
  );
}
