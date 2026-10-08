import { unwrap } from "@cronobit/shared";
import { applyTheme, type ThemePreference } from "@cronobit/ui";
import { useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useCallback, useEffect, useState } from "react";

import i18n from "../i18n";
import { api, login as apiLogin, logout as apiLogout, refreshSession } from "../lib/api";
import { type Me, SessionContext, type SessionState } from "../lib/session";

function applyPreferences(me: Me) {
  applyTheme(me.theme as ThemePreference);
  if (i18n.language !== me.locale) void i18n.changeLanguage(me.locale);
  document.documentElement.lang = me.locale;
}

async function fetchMe(): Promise<Me> {
  return unwrap(await api.GET("/api/v1/me"));
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SessionState>({ status: "loading" });
  const queryClient = useQueryClient();

  const reloadMe = useCallback(async () => {
    const me = await fetchMe();
    applyPreferences(me);
    setState({ status: "signed-in", me });
  }, []);

  useEffect(() => {
    let active = true;
    void (async () => {
      const token = await refreshSession().catch(() => null);
      if (!active) return;
      if (!token) {
        setState({ status: "anonymous" });
        return;
      }
      const me = await fetchMe().catch(() => null);
      if (!active) return;
      if (me) applyPreferences(me);
      setState(me ? { status: "signed-in", me } : { status: "anonymous" });
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      await apiLogin(email, password);
      await reloadMe();
    },
    [reloadMe],
  );

  const logout = useCallback(async () => {
    await apiLogout();
    queryClient.clear();
    setState({ status: "anonymous" });
  }, [queryClient]);

  return (
    <SessionContext.Provider value={{ state, login, logout, reloadMe }}>
      {children}
    </SessionContext.Provider>
  );
}
