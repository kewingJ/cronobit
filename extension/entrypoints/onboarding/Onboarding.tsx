import { ApiError, createApiClient, normalizeServerUrl, unwrap } from "@cronobit/shared";
import { Badge, Button, Input } from "@cronobit/ui";
import { CircleCheck } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import { browser } from "wxt/browser";

import { login } from "../../src/lib/auth";
import { send } from "../../src/lib/messages";
import { profileItem, serverUrlItem } from "../../src/lib/storage";

type Step = "server" | "login" | "done";

export function Onboarding() {
  const { t } = useTranslation();
  const [step, setStep] = useState<Step>("server");
  const [url, setUrl] = useState("");
  const [server, setServer] = useState<{ url: string; version: string; mode: string } | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const testConnection = (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    let normalized: string;
    try {
      normalized = normalizeServerUrl(url);
    } catch {
      setError(t("onboarding.invalidUrl"));
      return;
    }
    // Must run inside the click: Chrome only shows the permission prompt for a user gesture.
    const permission = browser.permissions.request({
      origins: [`${new URL(normalized).origin}/*`],
    });
    setBusy(true);
    void (async () => {
      try {
        if (!(await permission)) {
          setError(t("onboarding.permissionDenied"));
          return;
        }
        const health = unwrap(await createApiClient(normalized).GET("/api/v1/health"));
        if (health.name !== "cronobit") {
          setError(t("onboarding.notCronobit"));
          return;
        }
        setServer({ url: normalized, version: health.version, mode: health.mode });
        setStep("login");
      } catch (exc) {
        setError(
          exc instanceof ApiError
            ? t("onboarding.notCronobit")
            : t("onboarding.unreachable", { url: normalized }),
        );
      } finally {
        setBusy(false);
      }
    })();
  };

  const signIn = async (event: FormEvent) => {
    event.preventDefault();
    if (!server) return;
    setBusy(true);
    setError(null);
    try {
      await login(server.url, email, password);
      await serverUrlItem.setValue(server.url);
      await send({ type: "SESSION_STARTED" });
      setName((await profileItem.getValue())?.name ?? "");
      setStep("done");
    } catch (exc) {
      if (exc instanceof ApiError && exc.status === 429) setError(t("onboarding.tooManyAttempts"));
      else if (exc instanceof ApiError && exc.status === 401)
        setError(t("onboarding.badCredentials"));
      else setError(t("onboarding.unreachable", { url: server.url }));
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6 py-12 text-text">
      <img src="/icons/icon-48.png" alt="" className="size-10" />
      <h1 className="mt-4 text-2xl font-semibold tracking-[-0.01em]">
        {step === "done" ? t("onboarding.doneTitle", { name }) : t("onboarding.title")}
      </h1>

      {step === "server" && (
        <form onSubmit={testConnection} className="mt-2 flex flex-col gap-4">
          <p className="text-text-muted">{t("onboarding.intro")}</p>
          <Input
            label={t("onboarding.serverLabel")}
            hint={t("onboarding.serverHint")}
            error={error ?? undefined}
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            placeholder="http://192.168.1.50"
            autoFocus
            required
            inputMode="url"
          />
          <p className="text-xs text-text-muted">{t("onboarding.permissionWhy")}</p>
          <Button type="submit" size="lg" loading={busy}>
            {busy ? t("onboarding.testing") : t("onboarding.test")}
          </Button>
        </form>
      )}

      {step === "login" && server && (
        <form onSubmit={(event) => void signIn(event)} className="mt-2 flex flex-col gap-4">
          <Badge tone="success" icon={<CircleCheck aria-hidden className="size-4" />}>
            <span className="text-sm">
              {t("onboarding.connected", { version: server.version, mode: server.mode })}
            </span>
          </Badge>
          <h2 className="mt-2 text-base font-semibold">{t("onboarding.loginTitle")}</h2>
          <Input
            label={t("onboarding.email")}
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoFocus
            required
          />
          <Input
            label={t("onboarding.password")}
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            error={error ?? undefined}
            required
          />
          <Button type="submit" size="lg" loading={busy}>
            {busy ? t("onboarding.loggingIn") : t("onboarding.login")}
          </Button>
          <button
            type="button"
            onClick={() => setStep("server")}
            className="self-start text-[13px] text-text-muted hover:text-text"
          >
            {t("onboarding.back")}
          </button>
        </form>
      )}

      {step === "done" && (
        <div className="mt-2 flex flex-col gap-4">
          <p className="text-text-muted">{t("onboarding.doneText")}</p>
          <Button variant="secondary" onClick={() => window.close()} className="self-start">
            {t("onboarding.close")}
          </Button>
        </div>
      )}
    </main>
  );
}
