import { ApiError } from "@cronobit/shared";
import { Button, Input } from "@cronobit/ui";
import { Navigate, useNavigate, useSearch } from "@tanstack/react-router";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { useSession } from "../lib/session";

export function LoginPage() {
  const { t } = useTranslation();
  const { state, login } = useSession();
  const { next } = useSearch({ from: "/login" });
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (state.status === "signed-in") return <Navigate to={next ?? "/semana"} />;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
      await navigate({ to: next ?? "/semana" });
    } catch (exc) {
      setError(
        exc instanceof ApiError && exc.status === 429
          ? t("login.tooMany")
          : exc instanceof ApiError && exc.status === 401
            ? t("login.bad")
            : t("common.error"),
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-bg px-4 text-text">
      <form
        onSubmit={(event) => void submit(event)}
        className="flex w-full max-w-sm flex-col gap-4 rounded-lg border border-border bg-surface p-6"
      >
        <img src="/icon-32.png" alt="" className="size-8" />
        <h1 className="text-xl font-semibold tracking-[-0.01em]">{t("login.title")}</h1>
        <Input
          label={t("login.email")}
          type="email"
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          autoFocus
          required
        />
        <Input
          label={t("login.password")}
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={error ?? undefined}
          required
        />
        <Button type="submit" size="lg" loading={busy}>
          {t("login.submit")}
        </Button>
      </form>
    </main>
  );
}
