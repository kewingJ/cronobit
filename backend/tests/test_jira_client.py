import httpx
import pytest
import respx

from app.integrations.jira.base import (
    JiraAuthError,
    JiraNotFound,
    JiraRateLimited,
    JiraUnavailable,
)
from app.integrations.jira.cloud_api_token import JiraCloudApiTokenClient, normalize_cloud_site

SITE = "https://acme.atlassian.net"
ISSUE = {
    "id": "10042",
    "key": "PAY-482",
    "fields": {
        "summary": "Validar webhook",
        "project": {"key": "PAY", "name": "Pagos"},
        "issuetype": {"name": "Task"},
        "status": {"name": "En curso", "statusCategory": {"key": "indeterminate"}},
    },
}


class Sleeps:
    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


@pytest.fixture
def sleeps() -> Sleeps:
    return Sleeps()


@pytest.fixture
def client(sleeps: Sleeps) -> JiraCloudApiTokenClient:
    return JiraCloudApiTokenClient(SITE, "ana@acme.com", "token-123456", sleep=sleeps)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("acme.atlassian.net", SITE),
        ("https://ACME.atlassian.net/", SITE),
        (" https://acme.atlassian.net ", SITE),
    ],
)
def test_normalize_cloud_site(raw: str, expected: str) -> None:
    assert normalize_cloud_site(raw) == expected


@pytest.mark.parametrize("raw", ["https://jira.acme.com", "http://acme.atlassian.net", "acme"])
def test_rejects_non_cloud_sites(raw: str) -> None:
    with pytest.raises(ValueError, match=r"atlassian\.net"):
        normalize_cloud_site(raw)


@respx.mock
async def test_myself_uses_basic_auth(client: JiraCloudApiTokenClient) -> None:
    route = respx.get(f"{SITE}/rest/api/3/myself").respond(
        json={"accountId": "abc", "displayName": "Ana", "emailAddress": "ana@acme.com"}
    )

    user = await client.get_myself()

    assert user.display_name == "Ana"
    assert route.calls.last.request.headers["Authorization"].startswith("Basic ")


@respx.mock
async def test_401_is_an_auth_error(client: JiraCloudApiTokenClient) -> None:
    respx.get(f"{SITE}/rest/api/3/myself").respond(401)

    with pytest.raises(JiraAuthError):
        await client.get_myself()


@respx.mock
async def test_404_is_not_found(client: JiraCloudApiTokenClient) -> None:
    respx.get(f"{SITE}/rest/api/3/issue/PAY-1").respond(404)

    with pytest.raises(JiraNotFound):
        await client.get_issue("PAY-1")


@respx.mock
async def test_429_waits_retry_after_then_succeeds(
    client: JiraCloudApiTokenClient, sleeps: Sleeps
) -> None:
    respx.get(f"{SITE}/rest/api/3/issue/PAY-482").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "2"}),
            httpx.Response(200, json=ISSUE),
        ]
    )

    issue = await client.get_issue("PAY-482")

    assert issue.summary == "Validar webhook"
    assert sleeps.calls == [2.0]


@respx.mock
async def test_long_retry_after_is_handed_to_the_caller(client: JiraCloudApiTokenClient) -> None:
    respx.get(f"{SITE}/rest/api/3/myself").respond(429, headers={"Retry-After": "120"})

    with pytest.raises(JiraRateLimited) as info:
        await client.get_myself()

    assert info.value.retry_after == 120


@respx.mock
async def test_5xx_is_retried_with_backoff(client: JiraCloudApiTokenClient, sleeps: Sleeps) -> None:
    respx.get(f"{SITE}/rest/api/3/issue/PAY-482").mock(
        side_effect=[httpx.Response(503), httpx.Response(502), httpx.Response(200, json=ISSUE)]
    )

    issue = await client.get_issue("PAY-482")

    assert issue.key == "PAY-482"
    assert len(sleeps.calls) == 2


@respx.mock
async def test_5xx_gives_up_after_three_attempts(client: JiraCloudApiTokenClient) -> None:
    route = respx.get(f"{SITE}/rest/api/3/myself").respond(503)

    with pytest.raises(JiraUnavailable):
        await client.get_myself()

    assert route.call_count == 3


@respx.mock
async def test_network_errors_are_unavailable(client: JiraCloudApiTokenClient) -> None:
    respx.get(f"{SITE}/rest/api/3/myself").mock(side_effect=httpx.ConnectError("down"))

    with pytest.raises(JiraUnavailable):
        await client.get_myself()


@respx.mock
async def test_search_uses_jql_endpoint_and_page_token(client: JiraCloudApiTokenClient) -> None:
    route = respx.post(f"{SITE}/rest/api/3/search/jql").respond(
        json={"issues": [ISSUE], "nextPageToken": "next-1", "isLast": False}
    )

    page = await client.search_issues("assignee = currentUser()", page_token="tok")

    body = route.calls.last.request.read()
    assert b'"nextPageToken":"tok"' in body.replace(b" ", b"")
    assert page.next_page_token == "next-1"
    assert page.issues[0].url == f"{SITE}/browse/PAY-482"
    assert page.issues[0].project_key == "PAY"
