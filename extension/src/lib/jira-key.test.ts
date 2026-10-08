import { describe, expect, it } from "vitest";

import { isJiraUrl, issueKeyFromUrl } from "./jira-key";

describe("issueKeyFromUrl", () => {
  it.each([
    ["https://acme.atlassian.net/browse/PAY-482", "PAY-482"],
    ["https://acme.atlassian.net/browse/PAY-482/", "PAY-482"],
    ["https://acme.atlassian.net/browse/A2_B-7?focusedCommentId=1", "A2_B-7"],
    ["https://acme.atlassian.net/jira/software/projects/PAY/boards/1?selectedIssue=PAY-9", "PAY-9"],
    ["https://acme.atlassian.net/jira/software/c/projects/PAY/issues/PAY-15", "PAY-15"],
    ["https://acme.atlassian.net/issues/?jql=project%3DPAY&selectedIssue=OPS-3", "OPS-3"],
    ["https://acme.atlassian.net/jira/your-work", null],
    ["https://acme.atlassian.net/browse/pay-1", null],
    ["https://acme.atlassian.net/jira/software/projects/PAY/boards/1?selectedIssue=bad", null],
    ["not a url", null],
  ])("%s → %s", (url, expected) => {
    expect(issueKeyFromUrl(url)).toBe(expected);
  });
});

describe("isJiraUrl", () => {
  it("recognizes Jira Cloud sites", () => {
    expect(isJiraUrl("https://acme.atlassian.net/browse/X-1")).toBe(true);
    expect(isJiraUrl("https://github.com/acme")).toBe(false);
  });
});
