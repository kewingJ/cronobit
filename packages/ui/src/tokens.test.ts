// @vitest-environment node
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const css = readFileSync(new URL("./tokens.css", import.meta.url), "utf8");

function block(selectorStart: string): Record<string, string> {
  const start = css.indexOf(selectorStart);
  const body = css.slice(css.indexOf("{", start) + 1, css.indexOf("}", start));
  const tokens: Record<string, string> = {};
  for (const match of body.matchAll(/(--color-[\w-]+):\s*(#[0-9a-f]{6})/gi)) {
    tokens[match[1]!] = match[2]!;
  }
  return tokens;
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const value = parseInt(hex.slice(i, i + 2), 16) / 255;
    return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}

function contrast(a: string, b: string): number {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high! + 0.05) / (low! + 0.05);
}

const light = block(":root {");
const dark = { ...light, ...block(':root[data-theme="dark"]') };

// Text pairs actually used by the components (WCAG 2.1 AA, normal text: 4.5:1).
const pairs: Array<[string, string]> = [
  ["--color-text", "--color-bg"],
  ["--color-text", "--color-surface"],
  ["--color-text", "--color-surface-2"],
  ["--color-text", "--color-accent-soft"],
  ["--color-text-muted", "--color-bg"],
  ["--color-text-muted", "--color-surface"],
  ["--color-text-muted", "--color-surface-2"],
  ["--color-accent", "--color-surface"],
  ["--color-accent-contrast", "--color-accent"],
  ["--color-accent-contrast", "--color-accent-hover"],
  ["--color-progress-text", "--color-surface"],
  ["--color-progress-text", "--color-bg"],
  ["--color-success", "--color-surface"],
  ["--color-success", "--color-bg"],
  ["--color-warning", "--color-surface"],
  ["--color-danger", "--color-surface"],
  ["--color-danger", "--color-bg"],
  ["--color-danger-contrast", "--color-danger-strong"],
];

describe.each([
  ["light", light],
  ["dark", dark],
])("%s theme contrast", (_, tokens) => {
  it.each(pairs)("%s on %s meets AA", (foreground, background) => {
    expect(contrast(tokens[foreground]!, tokens[background]!)).toBeGreaterThanOrEqual(4.5);
  });
});
