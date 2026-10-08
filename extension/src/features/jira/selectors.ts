/**
 * Where to place the button inside Jira's issue view. Jira changes its DOM often: keep this
 * list ordered (most specific first) and update it here when the button stops appearing in
 * place. If none matches, the button floats in the bottom-right corner — never fails silently.
 */
export const ANCHOR_SELECTORS = [
  // Breadcrumbs above the summary in the issue view (full page and modal).
  '[data-testid="issue.views.issue-base.foundation.breadcrumbs.breadcrumb-current-issue-container"]',
  '[data-testid="issue.views.issue-base.foundation.breadcrumbs.current-issue.item"]',
  '[data-testid^="issue.views.issue-base.foundation.breadcrumbs"]',
  // Older and alternative layouts.
  '[data-testid="issue-view-heading-breadcrumbs"]',
  '[data-testid="issue.views.issue-base.foundation.summary.heading"]',
] as const;

export const SUMMARY_SELECTORS = [
  '[data-testid="issue.views.issue-base.foundation.summary.heading"]',
  '[data-testid="issue-field-summary.ui.issue-field-summary-inline-edit--container"]',
  "h1",
] as const;

export function findAnchor(root: ParentNode): Element | null {
  for (const selector of ANCHOR_SELECTORS) {
    const element = root.querySelector(selector);
    if (element) return element;
  }
  return null;
}

/** The issue summary from the page, falling back to the tab title ("[KEY] Summary - Jira"). */
export function readSummary(doc: Document, key: string): string {
  for (const selector of SUMMARY_SELECTORS) {
    const text = doc.querySelector(selector)?.textContent?.trim();
    if (text) return text;
  }
  return doc.title
    .replace(`[${key}]`, "")
    .replace(/\s+-\s+Jira.*$/, "")
    .trim();
}
