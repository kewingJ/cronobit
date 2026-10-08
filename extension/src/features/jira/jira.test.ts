import { describe, expect, it } from "vitest";

import { buttonMode, elapsedLabel } from "./button-state";
import { buttonLabels } from "./labels";
import { findAnchor, readSummary } from "./selectors";

function page(html: string, title = ""): Document {
  const doc = document.implementation.createHTMLDocument(title);
  doc.body.innerHTML = html;
  return doc;
}

describe("findAnchor", () => {
  it("prefers the breadcrumbs of the issue view", () => {
    const doc = page(`
      <h1 data-testid="issue.views.issue-base.foundation.summary.heading">Validar webhook</h1>
      <div data-testid="issue.views.issue-base.foundation.breadcrumbs.breadcrumb-current-issue-container"></div>
    `);

    expect(findAnchor(doc)?.getAttribute("data-testid")).toContain(
      "breadcrumb-current-issue-container",
    );
  });

  it("returns null when Jira's layout is unknown (the button then floats)", () => {
    expect(findAnchor(page("<main><h2>Board</h2></main>"))).toBeNull();
  });
});

describe("readSummary", () => {
  it("reads the heading", () => {
    const doc = page(
      '<h1 data-testid="issue.views.issue-base.foundation.summary.heading"> Validar webhook </h1>',
    );
    expect(readSummary(doc, "PAY-482")).toBe("Validar webhook");
  });

  it("falls back to the tab title", () => {
    expect(readSummary(page("", "[PAY-482] Validar webhook - Jira"), "PAY-482")).toBe(
      "Validar webhook",
    );
  });
});

describe("buttonMode", () => {
  const running = {
    id: "e1",
    description: "PAY-482 · Validar",
    started_at: "2026-10-07T10:00:00Z",
  };

  it.each([
    [false, null, {}, "signed-out"],
    [true, null, {}, "idle"],
    [true, running, { e1: "PAY-482" }, "running-here"],
    [true, running, {}, "running-here"],
    [true, running, { e1: "OPS-1" }, "idle"],
    [true, { ...running, description: "Daily" }, {}, "idle"],
    [true, { ...running, description: "", task: { key: "PAY-482" } }, {}, "running-here"],
    [true, { ...running, description: "", task: { key: "OPS-1" } }, { e1: "PAY-482" }, "idle"],
  ] as const)("signedIn=%s → %s", (signedIn, current, keys, expected) => {
    expect(buttonMode("PAY-482", signedIn, current, keys)).toBe(expected);
  });
});

describe("elapsedLabel", () => {
  it("formats the running time", () => {
    expect(elapsedLabel("2026-10-07T10:00:00Z", Date.parse("2026-10-07T10:12:30Z"))).toBe(
      "0:12:30",
    );
  });
});

describe("buttonLabels", () => {
  it("follows the language chosen in Options, then the browser", () => {
    expect(buttonLabels("en", "es-NI").start).toBe("Start");
    expect(buttonLabels(null, "es-NI").start).toBe("Iniciar");
    expect(buttonLabels(null, "en-US").stop).toBe("Stop this issue's timer");
    expect(buttonLabels(null, "fr-FR").start).toBe("Iniciar");
  });
});
