from typing import Any

from app.integrations.jira.base import JiraIssue

ISSUE_FIELDS = ["summary", "project", "issuetype", "status"]


def issue_from_json(data: dict[str, Any], site_url: str) -> JiraIssue:
    fields = data.get("fields") or {}
    project = fields.get("project") or {}
    status = fields.get("status") or {}
    return JiraIssue(
        id=str(data["id"]),
        key=data["key"],
        summary=fields.get("summary") or "",
        url=f"{site_url.rstrip('/')}/browse/{data['key']}",
        project_key=project.get("key") or data["key"].split("-")[0],
        project_name=project.get("name") or project.get("key") or "",
        status=status.get("name"),
        status_category=(status.get("statusCategory") or {}).get("key"),
        issue_type=(fields.get("issuetype") or {}).get("name"),
    )
