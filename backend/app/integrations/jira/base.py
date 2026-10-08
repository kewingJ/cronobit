"""Provider-neutral Jira interface. The extension never talks to Jira: only the backend does."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


class JiraError(Exception):
    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


class JiraAuthError(JiraError):
    """Credentials rejected (401/403): the person must reconnect."""


class JiraNotFound(JiraError):
    pass


class JiraRateLimited(JiraError):
    def __init__(self, message: str, *, retry_after: float) -> None:
        super().__init__(message, status=429)
        self.retry_after = retry_after


class JiraUnavailable(JiraError):
    """Network failure or 5xx after retries."""


@dataclass(frozen=True)
class JiraUser:
    account_id: str
    display_name: str
    email: str | None = None
    time_zone: str | None = None


@dataclass(frozen=True)
class JiraIssue:
    id: str
    key: str
    summary: str
    url: str
    project_key: str
    project_name: str
    status: str | None = None
    status_category: str | None = None
    issue_type: str | None = None


@dataclass(frozen=True)
class IssuePage:
    issues: list[JiraIssue] = field(default_factory=list)
    next_page_token: str | None = None


@dataclass(frozen=True)
class Worklog:
    id: str
    started: datetime
    seconds: int


@dataclass(frozen=True)
class Transition:
    """A move the issue's workflow allows from its current status."""

    id: str
    name: str
    to_status: str
    to_category: str | None  # "new", "indeterminate" (in progress) or "done"


class JiraClient(Protocol):
    async def get_myself(self) -> JiraUser: ...

    async def search_issues(
        self, jql: str, *, page_token: str | None = None, max_results: int = 50
    ) -> IssuePage: ...

    async def get_issue(self, key: str) -> JiraIssue: ...

    async def add_worklog(
        self, key: str, *, started: datetime, seconds: int, comment: str
    ) -> str: ...

    async def update_worklog(
        self, key: str, worklog_id: str, *, started: datetime, seconds: int, comment: str
    ) -> None: ...

    async def delete_worklog(self, key: str, worklog_id: str) -> None: ...

    async def get_transitions(self, key: str) -> list[Transition]: ...

    async def transition_issue(self, key: str, transition_id: str) -> None: ...

    async def aclose(self) -> None: ...
