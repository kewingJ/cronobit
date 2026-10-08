import en from "../../i18n/en.json";
import es from "../../i18n/es.json";
import type { ButtonLabels } from "./button";

/** Button texts in the person's language: their choice in Options, else the browser's. */
export function buttonLabels(
  language: "es" | "en" | null,
  browserLanguage: string = navigator.language,
): ButtonLabels {
  const resolved = language ?? (browserLanguage.slice(0, 2) === "en" ? "en" : "es");
  return resolved === "en" ? en.jiraButton : es.jiraButton;
}
