/** Jira issue keys: project key (letter + letters/digits/_) + "-" + number. */
const KEY = /[A-Z][A-Z0-9_]+-\d+/;

/**
 * Finds the issue a Jira URL is showing: `/browse/KEY-1`, `?selectedIssue=KEY-1` (boards,
 * backlog, search) or `/issues/KEY-1`. The URL is reliable; the DOM is only a fallback.
 */
export function issueKeyFromUrl(url: string): string | null {
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return null;
  }
  const selected = parsed.searchParams.get("selectedIssue");
  if (selected && new RegExp(`^${KEY.source}$`).test(selected)) return selected;
  const match = parsed.pathname.match(new RegExp(`/(?:browse|issues)/(${KEY.source})(?:/|$)`));
  return match?.[1] ?? null;
}

export function isJiraUrl(url: string): boolean {
  try {
    return new URL(url).hostname.endsWith(".atlassian.net");
  } catch {
    return false;
  }
}
