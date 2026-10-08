"""Jira Data Center / Server with a Personal Access Token (Bearer), REST v2.

Prepared interface only: Phase 1 supports Jira Cloud. Implementing it means mirroring
JiraCloudApiTokenClient against `/rest/api/2` (search is `POST /rest/api/2/search` with
startAt pagination there) and plain-text worklog comments instead of ADF.
"""

from app.integrations.jira.base import IssuePage, JiraIssue, JiraUser


class JiraDataCenterPatClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.site_url = base_url.rstrip("/")
        self._token = token

    async def get_myself(self) -> JiraUser:
        raise NotImplementedError("Jira Data Center is not supported yet")

    async def search_issues(
        self, jql: str, *, page_token: str | None = None, max_results: int = 50
    ) -> IssuePage:
        raise NotImplementedError("Jira Data Center is not supported yet")

    async def get_issue(self, key: str) -> JiraIssue:
        raise NotImplementedError("Jira Data Center is not supported yet")

    async def add_worklog(self, *_: object, **__: object) -> str:
        raise NotImplementedError("Jira Data Center is not supported yet")

    async def update_worklog(self, *_: object, **__: object) -> None:
        raise NotImplementedError("Jira Data Center is not supported yet")

    async def delete_worklog(self, *_: object, **__: object) -> None:
        raise NotImplementedError("Jira Data Center is not supported yet")

    async def get_transitions(self, *_: object, **__: object) -> list[object]:
        raise NotImplementedError("Jira Data Center is not supported yet")

    async def transition_issue(self, *_: object, **__: object) -> None:
        raise NotImplementedError("Jira Data Center is not supported yet")

    async def aclose(self) -> None:
        return None
