export type ThemePreference = "system" | "light" | "dark";

/** Applies the theme to the document (tokens.css follows `data-theme`, or the OS for "system"). */
export function applyTheme(
  preference: ThemePreference,
  root: HTMLElement = document.documentElement,
) {
  if (preference === "system") {
    root.removeAttribute("data-theme");
  } else {
    root.setAttribute("data-theme", preference);
  }
}
