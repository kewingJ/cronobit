import { applyTheme } from "@cronobit/ui";
import { type ComponentType, StrictMode } from "react";
import { createRoot } from "react-dom/client";

import i18n from "../i18n";
import { preferencesItem } from "../lib/storage";
import "../styles.css";

/** Renders an extension page with the user's theme and language, kept in sync live. */
export function renderPage(App: ComponentType) {
  const apply = (prefs: Awaited<ReturnType<typeof preferencesItem.getValue>>) => {
    applyTheme(prefs.theme);
    if (prefs.language && i18n.language !== prefs.language)
      void i18n.changeLanguage(prefs.language);
    document.documentElement.lang = i18n.language;
  };
  void preferencesItem.getValue().then(apply);
  preferencesItem.watch(apply);

  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
