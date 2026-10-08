import { type Schemas, unwrap } from "@cronobit/shared";
import { Button, EmptyState, Input, Skeleton } from "@cronobit/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy } from "lucide-react";
import { type FormEvent, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, errorMessage } from "../lib/api";
import { isAtLeast, useMe } from "../lib/session";

type Role = Schemas["Role"];
type Member = Schemas["MemberOut"];

const ROLES: Role[] = ["member", "manager", "admin", "owner"];
const selectClass =
  "h-9 rounded-md border border-border-strong bg-surface px-2 text-sm disabled:opacity-60";

function MemberRow({
  member,
  canManage,
  isOwner,
  onError,
}: {
  member: Member;
  canManage: boolean;
  isOwner: boolean;
  onError: (text: string) => void;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const update = useMutation({
    mutationFn: async (body: Schemas["MemberPatch"]) =>
      unwrap(
        await api.PATCH("/api/v1/members/{member_id}", {
          params: { path: { member_id: member.id } },
          body,
        }),
      ),
    onError: (exc) => onError(errorMessage(exc, t("common.error"))),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["members"] }),
  });
  // Only an owner can grant or change the owner role (the API enforces it as well).
  const editable = canManage && (isOwner || member.role !== "owner");

  return (
    <tr className="border-b border-border">
      <td className="py-2.5 pr-3">
        <p className={`font-medium ${member.active ? "" : "text-text-muted"}`}>{member.name}</p>
        <p className="text-[13px] text-text-muted">{member.email}</p>
      </td>
      <td className="py-2.5 pr-3">
        {editable ? (
          <select
            className={selectClass}
            value={member.role}
            disabled={update.isPending}
            aria-label={t("team.roleOf", { name: member.name })}
            onChange={(event) => update.mutate({ role: event.target.value as Role })}
          >
            {ROLES.filter((role) => isOwner || role !== "owner").map((role) => (
              <option key={role} value={role}>
                {t(`roles.${role}`)}
              </option>
            ))}
          </select>
        ) : (
          <span className="text-sm">{t(`roles.${member.role}`)}</span>
        )}
      </td>
      <td className="py-2.5 pr-3 text-sm text-text-muted">
        {member.active ? t("team.active") : t("team.inactive")}
      </td>
      <td className="py-2.5 text-right">
        {editable && (
          <Button
            size="sm"
            variant="ghost"
            loading={update.isPending}
            onClick={() => update.mutate({ active: !member.active })}
          >
            {member.active ? t("team.deactivate") : t("team.activate")}
          </Button>
        )}
      </td>
    </tr>
  );
}

function CopyLink({ link }: { link: string }) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState(false);
  const id = useId();
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-[13px] font-medium">
        {t("team.link")}
      </label>
      <div className="flex gap-2">
        <input
          id={id}
          readOnly
          value={link}
          onFocus={(e) => e.currentTarget.select()}
          className="h-10 min-w-0 flex-1 rounded-md border border-border-strong bg-surface-2 px-3 text-sm"
        />
        <Button
          variant="secondary"
          icon={
            copied ? (
              <Check aria-hidden className="size-4" />
            ) : (
              <Copy aria-hidden className="size-4" />
            )
          }
          onClick={() => void navigator.clipboard.writeText(link).then(() => setCopied(true))}
        >
          {copied ? t("team.copied") : t("team.copy")}
        </Button>
      </div>
    </div>
  );
}

export function TeamPage() {
  const { t, i18n } = useTranslation();
  const me = useMe();
  const queryClient = useQueryClient();
  const canManage = isAtLeast(me, "admin");
  const isOwner = isAtLeast(me, "owner");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<Role>("member");
  const [link, setLink] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const members = useQuery({
    queryKey: ["members"],
    queryFn: async () => unwrap(await api.GET("/api/v1/members")),
  });
  const invitations = useQuery({
    queryKey: ["invitations"],
    enabled: canManage,
    queryFn: async () => unwrap(await api.GET("/api/v1/invitations")),
  });

  const invite = useMutation({
    mutationFn: async () =>
      unwrap(await api.POST("/api/v1/invitations", { body: { email, role } })),
    onSuccess: (created) => {
      setLink(created.link);
      setEmail("");
      setError(null);
    },
    onError: (exc) => setError(errorMessage(exc, t("common.error"))),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["invitations"] }),
  });
  const revoke = useMutation({
    mutationFn: async (id: string) =>
      unwrap(
        await api.DELETE("/api/v1/invitations/{invitation_id}", {
          params: { path: { invitation_id: id } },
        }),
      ),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["invitations"] }),
  });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setLink(null);
    invite.mutate();
  };
  const date = new Intl.DateTimeFormat(i18n.language, { day: "numeric", month: "short" });

  return (
    <div className="flex max-w-4xl flex-col gap-8">
      <h1 className="text-2xl font-semibold tracking-[-0.01em]">{t("team.title")}</h1>

      <section className="flex flex-col gap-3">
        <h2 className="text-base font-semibold">{t("team.members")}</h2>
        {error && (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        )}
        {members.isPending ? (
          <Skeleton className="h-24 w-full" />
        ) : members.isError ? (
          <EmptyState
            title={t("common.error")}
            action={
              <Button size="sm" variant="secondary" onClick={() => void members.refetch()}>
                {t("common.retry")}
              </Button>
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px]">
              <thead>
                <tr className="border-b border-border text-left text-[13px] text-text-muted">
                  <th className="py-2 font-medium">{t("team.name")}</th>
                  <th className="py-2 font-medium">{t("team.role")}</th>
                  <th className="py-2 font-medium">{t("team.status")}</th>
                  <th className="py-2">
                    <span className="sr-only">{t("common.edit")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {members.data.map((member) => (
                  <MemberRow
                    key={member.id}
                    member={member}
                    canManage={canManage && member.user_id !== me.id}
                    isOwner={isOwner}
                    onError={setError}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!canManage && <p className="text-[13px] text-text-muted">{t("team.onlyAdmins")}</p>}
      </section>

      {canManage && (
        <section className="flex flex-col gap-4 border-t border-border pt-6">
          <div>
            <h2 className="text-base font-semibold">{t("team.inviteTitle")}</h2>
            <p className="text-[13px] text-text-muted">{t("team.inviteHint")}</p>
          </div>
          <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
            <div className="min-w-60 flex-1">
              <Input
                label={t("team.email")}
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <label className="flex flex-col gap-1">
              <span className="text-[13px] font-medium">{t("team.role")}</span>
              <select
                className={`${selectClass} h-10`}
                value={role}
                onChange={(e) => setRole(e.target.value as Role)}
              >
                {ROLES.filter((value) => isOwner || value !== "owner").map((value) => (
                  <option key={value} value={value}>
                    {t(`roles.${value}`)}
                  </option>
                ))}
              </select>
            </label>
            <Button type="submit" loading={invite.isPending}>
              {t("team.invite")}
            </Button>
          </form>
          {link && <CopyLink link={link} />}

          <div className="flex flex-col gap-2">
            <h3 className="text-[13px] font-medium text-text-muted">{t("team.pending")}</h3>
            {invitations.data?.length ? (
              <ul>
                {invitations.data.map((invitation) => (
                  <li
                    key={invitation.id}
                    className="flex items-center justify-between gap-3 border-b border-border py-2.5 text-sm"
                  >
                    <span className="min-w-0 truncate">
                      {invitation.email}
                      <span className="ml-2 text-text-muted">
                        {t(`roles.${invitation.role}`)} ·{" "}
                        {t("team.expires", { date: date.format(new Date(invitation.expires_at)) })}
                      </span>
                    </span>
                    <Button
                      size="sm"
                      variant="ghost"
                      loading={revoke.isPending && revoke.variables === invitation.id}
                      onClick={() => revoke.mutate(invitation.id)}
                    >
                      {t("team.revoke")}
                    </Button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-text-muted">{t("team.noPending")}</p>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
