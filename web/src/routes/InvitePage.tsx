import { unwrap } from "@cronobit/shared";
import { Button, EmptyState, Input } from "@cronobit/ui";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "@tanstack/react-router";
import { type FormEvent, type ReactNode, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, errorMessage, publicApi } from "../lib/api";
import { useSession } from "../lib/session";

export function InvitePage() {
  const { t } = useTranslation();
  const { token } = useParams({ from: "/invite/$token" });
  const { state, login, reloadMe } = useSession();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const preview = useQuery({
    queryKey: ["invitation", token],
    queryFn: async () =>
      unwrap(
        await publicApi.GET("/api/v1/invitations/by-token/{token}", {
          params: { path: { token } },
        }),
      ),
    retry: false,
  });

  const accept = async (event?: FormEvent) => {
    event?.preventDefault();
    if (!preview.data) return;
    setBusy(true);
    setError(null);
    try {
      if (state.status === "signed-in") {
        unwrap(
          await api.POST("/api/v1/invitations/by-token/{token}/accept", {
            params: { path: { token } },
            body: {},
          }),
        );
        await reloadMe();
      } else {
        unwrap(
          await publicApi.POST("/api/v1/invitations/by-token/{token}/accept", {
            params: { path: { token } },
            body: { name, password },
          }),
        );
        await login(preview.data.email, password);
      }
      await navigate({ to: "/semana" });
    } catch (exc) {
      setError(errorMessage(exc, t("common.error")));
    } finally {
      setBusy(false);
    }
  };

  const shell = (children: ReactNode) => (
    <main className="flex min-h-screen items-center justify-center bg-bg px-4 text-text">
      <div className="flex w-full max-w-sm flex-col gap-4 rounded-lg border border-border bg-surface p-6">
        <img src="/icon-32.png" alt="" className="size-8" />
        {children}
      </div>
    </main>
  );

  if (preview.isPending) return shell(<p className="text-text-muted">{t("common.loading")}</p>);
  if (preview.isError || !preview.data) {
    return shell(<EmptyState title={t("invite.invalid")} />);
  }
  const invitation = preview.data;
  const role = t(`roles.${invitation.role}`);
  const header = (
    <>
      <h1 className="text-xl font-semibold tracking-[-0.01em]">
        {t("invite.title", { org: invitation.org_name })}
      </h1>
      <p className="text-text-muted">{t("invite.role", { role })}</p>
    </>
  );

  if (state.status === "signed-in") {
    const sameEmail = state.me.email.toLowerCase() === invitation.email.toLowerCase();
    return shell(
      <>
        {header}
        {sameEmail ? (
          <Button size="lg" loading={busy} onClick={() => void accept()}>
            {t("invite.acceptSignedIn", { org: invitation.org_name })}
          </Button>
        ) : (
          <p role="alert" className="text-sm text-danger">
            {t("invite.wrongAccount", { email: invitation.email })}
          </p>
        )}
        {error && (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        )}
      </>,
    );
  }

  if (invitation.user_exists) {
    return shell(
      <>
        {header}
        <p>{t("invite.existing", { email: invitation.email })}</p>
        <Link
          to="/login"
          search={{ next: `/invite/${token}` }}
          className="text-sm font-medium text-accent hover:underline"
        >
          {t("login.submit")}
        </Link>
      </>,
    );
  }

  return shell(
    <form onSubmit={(event) => void accept(event)} className="flex flex-col gap-4">
      {header}
      <p className="text-[13px] text-text-muted">{t("invite.newAccount")}</p>
      <Input label={t("login.email")} value={invitation.email} disabled readOnly />
      <Input
        label={t("invite.name")}
        value={name}
        onChange={(event) => setName(event.target.value)}
        autoComplete="name"
        required
        autoFocus
      />
      <Input
        label={t("invite.password")}
        type="password"
        autoComplete="new-password"
        minLength={8}
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        error={error ?? undefined}
        required
      />
      <Button type="submit" size="lg" loading={busy}>
        {t("invite.create")}
      </Button>
    </form>,
  );
}
