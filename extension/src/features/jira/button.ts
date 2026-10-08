/**
 * The in-page button. Lives in a Shadow DOM so Jira's styles and ours never mix. Colors are
 * inherited from Jira (text color, font) so it fits both its light and dark themes; only the
 * running dot uses Cronobit's amber.
 */
import type { ButtonMode } from "./button-state";

const PROGRESS = "#E39A1E"; // --color-progress (timer running)
const ACCENT = "#3A3DAF"; // --color-accent (logo)

const STYLES = `
  :host { all: initial; color: inherit; display: inline-flex; vertical-align: middle; margin-inline-start: 8px; }
  :host([data-floating]) { position: fixed; right: 16px; bottom: 16px; z-index: 2147483000; margin: 0; }
  button {
    all: unset; box-sizing: border-box; display: inline-flex; align-items: center; gap: 6px;
    height: 32px; padding: 0 10px; border-radius: 4px; cursor: pointer;
    font: 500 14px/1 system-ui, -apple-system, "Segoe UI", sans-serif; color: inherit;
    border: 1px solid color-mix(in srgb, currentColor 22%, transparent);
    background: color-mix(in srgb, currentColor 4%, transparent);
    transition: background-color 150ms ease-out;
  }
  :host([data-floating]) button { color: #161A22; background: #FFFFFF; box-shadow: 0 1px 2px rgb(16 18 24 / .06), 0 8px 24px rgb(16 18 24 / .08); }
  button:hover { background: color-mix(in srgb, currentColor 10%, transparent); }
  button:focus-visible { outline: 2px solid ${ACCENT}; outline-offset: 2px; }
  .time { font-variant-numeric: tabular-nums; }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: ${PROGRESS}; }
  svg { width: 14px; height: 14px; flex: none; }
  @media (prefers-reduced-motion: reduce) { button { transition: none; } }
`;

const LOGO = `<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="7.5" fill="${ACCENT}"/><path d="M8 8V3.6M8 8l3 1.9" stroke="#fff" stroke-width="1.7" stroke-linecap="round"/></svg>`;

export interface ButtonLabels {
  start: string;
  stop: string;
  signIn: string;
}

export interface JiraButton {
  host: HTMLElement;
  render(mode: ButtonMode, elapsed: string | null): void;
  /** New texts (the person changed the language); shown on the next render. */
  setLabels(labels: ButtonLabels): void;
  onClick(handler: () => void): void;
}

export function createJiraButton(initial: ButtonLabels): JiraButton {
  let labels = initial;
  const host = document.createElement("cronobit-timer");
  const shadow = host.attachShadow({ mode: "open" });
  const style = document.createElement("style");
  style.textContent = STYLES;
  const button = document.createElement("button");
  button.type = "button";
  shadow.append(style, button);

  return {
    host,
    render(mode, elapsed) {
      if (mode === "running-here") {
        button.innerHTML = `<span class="dot" aria-hidden="true"></span><span class="time"></span>`;
        button.querySelector(".time")!.textContent = elapsed ?? "";
        button.setAttribute("aria-label", labels.stop);
        button.title = labels.stop;
      } else {
        const text = mode === "signed-out" ? labels.signIn : labels.start;
        button.innerHTML = `${LOGO}<span></span>`;
        button.querySelector("span")!.textContent = text;
        button.removeAttribute("aria-label");
        button.title = text;
      }
    },
    setLabels(next) {
      labels = next;
    },
    onClick(handler) {
      button.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        handler();
      });
    },
  };
}
