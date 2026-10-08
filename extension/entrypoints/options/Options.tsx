import { Button, type ThemePreference } from "@cronobit/ui";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { useStorageItem } from "../../src/hooks/useStorageItem";
import { send } from "../../src/lib/messages";
import {
  type Preferences,
  preferencesItem,
  profileItem,
  serverUrlItem,
} from "../../src/lib/storage";
import { openOnboarding } from "../../src/lib/navigation";
import { pageApi } from "../../src/ui/pageApi";
import { JiraSection } from "./JiraSection";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="border-t border-border py-6">
      <h2 className="text-sm font-medium text-text-muted">{title}</h2>
      <div className="mt-3 flex flex-col gap-3">{children}</div>
    </section>
  );
}

export function Options() {
  const { t } = useTranslation();
  const server = useStorageItem(serverUrlItem);
  const profile = useStorageItem(profileItem);
  const prefs = useStorageItem(preferencesItem);

  const save = async (changes: Partial<Preferences>) => {
    const next = { ...prefs.value, ...changes };
    await preferencesItem.setValue(next);
    if (profile.value) {
      // Best effort: keep the account's preference in sync for the web app.
      const api = await pageApi().catch(() => null);
      await api
        ?.PATCH("/api/v1/me", {
          body: { theme: next.theme, ...(next.language ? { locale: next.language } : {}) },
        })
        .catch(() => undefined);
    }
  };

  const themes: Array<[ThemePreference, string]> = [
    ["system", t("options.themeSystem")],
    ["light", t("options.themeLight")],
    ["dark", t("options.themeDark")],
  ];

  return (
    <main className="mx-auto max-w-xl px-6 py-12 text-text">
      <h1 className="text-2xl font-semibold tracking-[-0.01em]">{t("options.title")}</h1>

      <div className="mt-8">
        <Section title={t("options.server")}>
          <p className="font-medium break-all">{server.value ?? "—"}</p>
          <Button variant="secondary" size="sm" className="self-start" onClick={openOnboarding}>
            {t("options.changeServer")}
          </Button>
        </Section>

        <Section title={t("options.account")}>
          {profile.value ? (
            <>
              <p>
                <span className="font-medium">{profile.value.name}</span>{" "}
                <span className="text-text-muted">{profile.value.email}</span>
              </p>
              {profile.value.orgName && <p className="text-text-muted">{profile.value.orgName}</p>}
              <Button
                variant="secondary"
                size="sm"
                className="self-start"
                onClick={() => void send({ type: "LOGOUT" })}
              >
                {t("options.logout")}
              </Button>
            </>
          ) : (
            <p className="text-text-muted">{t("options.notSignedIn")}</p>
          )}
        </Section>

        {profile.value && (
          <Section title={t("options.jira")}>
            <JiraSection email={profile.value.email} />
          </Section>
        )}

        <Section title={t("options.appearance")}>
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 text-[13px] font-medium">{t("options.theme")}</legend>
            {themes.map(([value, label]) => (
              <label key={value} className="flex items-center gap-2">
                <input
                  type="radio"
                  name="theme"
                  checked={prefs.value.theme === value}
                  onChange={() => void save({ theme: value })}
                  className="accent-accent"
                />
                {label}
              </label>
            ))}
          </fieldset>
          <label className="flex flex-col gap-1">
            <span className="text-[13px] font-medium">{t("options.language")}</span>
            <select
              value={prefs.value.language ?? ""}
              onChange={(event) =>
                void save({ language: (event.target.value || null) as Preferences["language"] })
              }
              className="h-10 w-48 rounded-md border border-border-strong bg-surface px-3"
            >
              <option value="">{t("options.languageAuto")}</option>
              <option value="es">Español</option>
              <option value="en">English</option>
            </select>
          </label>
        </Section>
      </div>
    </main>
  );
}
