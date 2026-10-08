"""Jira Cloud with an API token (Basic auth email:token), REST v3."""

import asyncio
import random
import re
from datetime import datetime
from typing import Any

import httpx

from app.integrations.jira.adf import adf_paragraph, jira_datetime
from app.integrations.jira.base import (
    IssuePage,
    JiraAuthError,
    JiraError,
    JiraIssue,
    JiraNotFound,
    JiraRateLimited,
    JiraUnavailable,
    JiraUser,
    Transition,
)
from app.integrations.jira.mapping import ISSUE_FIELDS, issue_from_json

CLOUD_SITE = re.compile(r"^https://[a-z0-9][a-z0-9-]*\.atlassian\.net$")
TIMEOUT_SECONDS = 15.0
MAX_ATTEMPTS = 3
# Wait at most this long inline for a 429; longer waits are handed to the caller (jobs).
MAX_INLINE_RETRY_AFTER = 10.0


def normalize_cloud_site(site_url: str) -> str:
    site = site_url.strip().rstrip("/").lower()
    if not site.startswith("http"):
        site = f"https://{site}"
    if not CLOUD_SITE.match(site):
        raise ValueError("A Jira Cloud site looks like https://your-company.atlassian.net")
    return site


def _retry_after(response: httpx.Response) -> float:
    try:
        return max(0.0, float(response.headers.get("Retry-After", "5")))
    except ValueError:
        return 5.0


class JiraCloudApiTokenClient:
    def __init__(
        self,
        site_url: str,
        email: str,
        api_token: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Any = asyncio.sleep,
    ) -> None:
        self.site_url = normalize_cloud_site(site_url)
        self._sleep = sleep
        self._http = httpx.AsyncClient(
            base_url=self.site_url,
            auth=(email, api_token),
            timeout=TIMEOUT_SECONDS,
            headers={"Accept": "application/json"},
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        """Retries 429 (respecting Retry-After) and 5xx with backoff; never other errors."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = await self._http.request(method, path, **kwargs)
            except httpx.TransportError as exc:
                if attempt == MAX_ATTEMPTS:
                    raise JiraUnavailable(f"Jira could not be reached: {exc}") from exc
                await self._sleep(0.5 * 2 ** (attempt - 1) + random.random() / 4)  # noqa: S311
                continue

            if response.status_code == 429:
                wait = _retry_after(response)
                if attempt == MAX_ATTEMPTS or wait > MAX_INLINE_RETRY_AFTER:
                    raise JiraRateLimited("Jira rate limit reached", retry_after=wait)
                await self._sleep(wait)
                continue
            if response.status_code >= 500:
                if attempt == MAX_ATTEMPTS:
                    raise JiraUnavailable(
                        f"Jira answered {response.status_code}", status=response.status_code
                    )
                await self._sleep(0.5 * 2 ** (attempt - 1) + random.random() / 4)  # noqa: S311
                continue
            if response.status_code in (401, 403):
                raise JiraAuthError("Jira rejected the credentials", status=response.status_code)
            if response.status_code == 404:
                raise JiraNotFound("Not found in Jira", status=404)
            if response.status_code >= 400:
                raise JiraError(
                    f"Jira answered {response.status_code}", status=response.status_code
                )
            return response.json() if response.content else None
        raise JiraUnavailable("Jira could not be reached")  # pragma: no cover

    async def get_myself(self) -> JiraUser:
        data = await self._request("GET", "/rest/api/3/myself")
        return JiraUser(
            account_id=data["accountId"],
            display_name=data.get("displayName") or "",
            email=data.get("emailAddress"),
            time_zone=data.get("timeZone"),
        )

    async def search_issues(
        self, jql: str, *, page_token: str | None = None, max_results: int = 50
    ) -> IssuePage:
        body: dict[str, Any] = {"jql": jql, "fields": ISSUE_FIELDS, "maxResults": max_results}
        if page_token:
            body["nextPageToken"] = page_token
        data = await self._request("POST", "/rest/api/3/search/jql", json=body)
        issues = [issue_from_json(item, self.site_url) for item in data.get("issues", [])]
        return IssuePage(issues=issues, next_page_token=data.get("nextPageToken"))

    async def get_issue(self, key: str) -> JiraIssue:
        data = await self._request(
            "GET", f"/rest/api/3/issue/{key}", params={"fields": ",".join(ISSUE_FIELDS)}
        )
        return issue_from_json(data, self.site_url)

    # Worklogs -------------------------------------------------------------------------------

    @staticmethod
    def _worklog_body(started: datetime, seconds: int, comment: str) -> dict[str, Any]:
        body: dict[str, Any] = {"started": jira_datetime(started), "timeSpentSeconds": seconds}
        if comment.strip():
            body["comment"] = adf_paragraph(comment)
        return body

    async def add_worklog(self, key: str, *, started: datetime, seconds: int, comment: str) -> str:
        """Creates a worklog without touching the issue's remaining estimate."""
        data = await self._request(
            "POST",
            f"/rest/api/3/issue/{key}/worklog",
            params={"adjustEstimate": "leave", "notifyUsers": "false"},
            json=self._worklog_body(started, seconds, comment),
        )
        return str(data["id"])

    async def update_worklog(
        self, key: str, worklog_id: str, *, started: datetime, seconds: int, comment: str
    ) -> None:
        await self._request(
            "PUT",
            f"/rest/api/3/issue/{key}/worklog/{worklog_id}",
            params={"adjustEstimate": "leave", "notifyUsers": "false"},
            json=self._worklog_body(started, seconds, comment),
        )

    async def delete_worklog(self, key: str, worklog_id: str) -> None:
        await self._request(
            "DELETE",
            f"/rest/api/3/issue/{key}/worklog/{worklog_id}",
            params={"adjustEstimate": "leave", "notifyUsers": "false"},
        )

    # Workflow -------------------------------------------------------------------------------

    async def get_transitions(self, key: str) -> list[Transition]:
        data = await self._request("GET", f"/rest/api/3/issue/{key}/transitions")
        transitions = []
        for item in data.get("transitions", []):
            to = item.get("to") or {}
            if item.get("isAvailable") is False:
                continue
            transitions.append(
                Transition(
                    id=str(item["id"]),
                    name=item.get("name") or to.get("name") or "",
                    to_status=to.get("name") or item.get("name") or "",
                    to_category=(to.get("statusCategory") or {}).get("key"),
                )
            )
        return transitions

    async def transition_issue(self, key: str, transition_id: str) -> None:
        await self._request(
            "POST",
            f"/rest/api/3/issue/{key}/transitions",
            json={"transition": {"id": transition_id}},
        )
