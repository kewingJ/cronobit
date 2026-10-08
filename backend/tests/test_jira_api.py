from datetime import UTC, datetime, timedelta

import pytest
import respx
from cryptography.fernet import Fernet
from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Integration, IntegrationStatus, Project, Role, Task
from tests.factories import TEST_SECRET, headers_for, make_member, make_org

SITE = "https://acme.atlassian.net"
TOKEN = "atlassian-token-123"


def issue(number: int, project: str = "PAY", name: str = "Pagos") -> dict:
    return {
        "id": str(10000 + number),
        "key": f"{project}-{number}",
        "fields": {
            "summary": f"Issue {number}",
            "project": {"key": project, "name": name},
            "issuetype": {"name": "Task"},
            "status": {"name": "To Do", "statusCategory": {"key": "new"}},
        },
    }


@pytest.fixture
def settings() -> Settings:
    return Settings(
        app_mode="local",
        jwt_secret=TEST_SECRET,
        log_json=False,
        encryption_key=Fernet.generate_key().decode(),
    )


@pytest.fixture
async def people(session: AsyncSession) -> dict[str, dict[str, str]]:
    org = await make_org(session, "Equipo")
    ana, _ = await make_member(session, org, Role.MEMBER)
    beto, _ = await make_member(session, org, Role.MEMBER)
    return {"ana": headers_for(ana, org), "beto": headers_for(beto, org)}


async def connect(client: AsyncClient, headers: dict) -> dict:
    with respx.mock:
        respx.get(f"{SITE}/rest/api/3/myself").respond(
            json={"accountId": "acc-1", "displayName": "Ana Pérez"}
        )
        response = await client.post(
            "/api/v1/jira/connections",
            headers=headers,
            json={"site_url": "acme.atlassian.net", "email": "ana@acme.com", "api_token": TOKEN},
        )
    assert response.status_code == 201, response.text
    return response.json()


async def test_connect_stores_token_encrypted(
    client: AsyncClient, session: AsyncSession, people: dict
) -> None:
    body = await connect(client, people["ana"])

    stored = await session.scalar(select(Integration))
    assert body["account_name"] == "Ana Pérez"
    assert body["site_url"] == SITE
    assert "api_token" not in body
    assert stored is not None and TOKEN.encode() not in stored.credentials_enc


@respx.mock
async def test_wrong_token_is_rejected(client: AsyncClient, people: dict) -> None:
    respx.get(f"{SITE}/rest/api/3/myself").respond(401)

    response = await client.post(
        "/api/v1/jira/connections",
        headers=people["ana"],
        json={"site_url": SITE, "email": "ana@acme.com", "api_token": TOKEN},
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"]["field"] == "api_token"


async def test_only_jira_cloud_sites(client: AsyncClient, people: dict) -> None:
    response = await client.post(
        "/api/v1/jira/connections",
        headers=people["ana"],
        json={"site_url": "https://jira.acme.com", "email": "ana@acme.com", "api_token": TOKEN},
    )

    assert response.status_code == 422


async def test_connections_are_personal(client: AsyncClient, people: dict) -> None:
    mine = await connect(client, people["ana"])

    beto_sees = await client.get("/api/v1/jira/connections", headers=people["beto"])
    beto_deletes = await client.delete(
        f"/api/v1/jira/connections/{mine['id']}", headers=people["beto"]
    )
    ana_deletes = await client.delete(
        f"/api/v1/jira/connections/{mine['id']}", headers=people["ana"]
    )

    assert beto_sees.json() == []
    assert beto_deletes.status_code == 404
    assert ana_deletes.status_code == 204


async def test_import_my_issues_creates_tasks_and_projects(
    client: AsyncClient, session: AsyncSession, people: dict
) -> None:
    await connect(client, people["ana"])

    with respx.mock:
        route = respx.post(f"{SITE}/rest/api/3/search/jql").mock(
            side_effect=[
                Response(200, json={"issues": [issue(1), issue(2)], "nextPageToken": "p2"}),
                Response(200, json={"issues": [issue(3, "OPS", "Operaciones")], "isLast": True}),
            ]
        )
        first = await client.post("/api/v1/jira/import-my-issues", headers=people["ana"])
    with respx.mock:
        respx.post(f"{SITE}/rest/api/3/search/jql").respond(json={"issues": [issue(1)]})
        second = await client.post("/api/v1/jira/import-my-issues", headers=people["ana"])

    assert route.call_count == 2
    assert first.json()["created"] == 3
    assert second.json() == {**second.json(), "created": 0, "updated": 1}
    projects = {p.jira_project_key: p.name for p in await session.scalars(select(Project))}
    assert projects == {"PAY": "Pagos", "OPS": "Operaciones"}
    task = await session.scalar(select(Task).where(Task.external_key == "PAY-1"))
    assert task is not None and task.external_url == f"{SITE}/browse/PAY-1"


async def test_jira_project_gets_key_suffix_when_name_is_taken(
    client: AsyncClient, session: AsyncSession, people: dict
) -> None:
    await connect(client, people["ana"])
    me = await client.get("/api/v1/me", headers=people["ana"])
    session.add(Project(org_id=me.json()["memberships"][0]["org_id"], name="Pagos"))
    await session.flush()

    with respx.mock:
        respx.get(f"{SITE}/rest/api/3/issue/PAY-1").respond(json=issue(1))
        await client.get("/api/v1/jira/issues/PAY-1", headers=people["ana"])

    names = set(await session.scalars(select(Project.name)))
    assert names == {"Pagos", "Pagos (PAY)"}


async def test_resolve_issue_is_cached_for_15_minutes(
    client: AsyncClient, session: AsyncSession, people: dict
) -> None:
    await connect(client, people["ana"])

    with respx.mock:
        route = respx.get(f"{SITE}/rest/api/3/issue/PAY-7").respond(json=issue(7))
        first = await client.get("/api/v1/jira/issues/pay-7", headers=people["ana"])
        cached = await client.get("/api/v1/jira/issues/PAY-7", headers=people["ana"])
        task = await session.scalar(select(Task).where(Task.external_key == "PAY-7"))
        assert task is not None
        task.updated_at = datetime.now(UTC) - timedelta(minutes=20)
        await session.flush()
        refreshed = await client.get("/api/v1/jira/issues/PAY-7", headers=people["ana"])

    assert first.json()["external_key"] == "PAY-7"
    assert cached.json()["id"] == first.json()["id"]
    assert refreshed.status_code == 200
    assert route.call_count == 2


async def test_resolve_requires_connection(client: AsyncClient, people: dict) -> None:
    response = await client.get("/api/v1/jira/issues/PAY-1", headers=people["beto"])

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "jira_not_connected"


async def test_invalid_issue_key(client: AsyncClient, people: dict) -> None:
    await connect(client, people["ana"])

    response = await client.get("/api/v1/jira/issues/not-a-key", headers=people["ana"])

    assert response.status_code == 422


async def test_revoked_token_asks_to_reconnect(
    client: AsyncClient, session: AsyncSession, people: dict
) -> None:
    await connect(client, people["ana"])

    with respx.mock:
        respx.post(f"{SITE}/rest/api/3/search/jql").respond(401)
        response = await client.post("/api/v1/jira/import-my-issues", headers=people["ana"])

    stored = await session.scalar(select(Integration))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "jira_reauth_required"
    assert stored is not None and stored.status == IntegrationStatus.REAUTH_REQUIRED


async def test_rate_limit_is_passed_through(client: AsyncClient, people: dict) -> None:
    await connect(client, people["ana"])

    with respx.mock:
        respx.get(f"{SITE}/rest/api/3/issue/PAY-9").respond(429, headers={"Retry-After": "120"})
        response = await client.get("/api/v1/jira/issues/PAY-9", headers=people["ana"])

    assert response.status_code == 429
    assert response.headers["retry-after"] == "120"


async def test_missing_encryption_key_is_explained(
    client: AsyncClient, people: dict, settings: Settings
) -> None:
    settings.encryption_key = ""

    with respx.mock:
        respx.get(f"{SITE}/rest/api/3/myself").respond(json={"accountId": "a", "displayName": "A"})
        response = await client.post(
            "/api/v1/jira/connections",
            headers=people["ana"],
            json={"site_url": SITE, "email": "ana@acme.com", "api_token": TOKEN},
        )

    assert response.status_code == 503
    assert "ENCRYPTION_KEY" in response.json()["error"]["message"]


async def test_jira_tasks_cannot_be_renamed(client: AsyncClient, people: dict) -> None:
    await connect(client, people["ana"])
    with respx.mock:
        respx.get(f"{SITE}/rest/api/3/issue/PAY-3").respond(json=issue(3))
        task = (await client.get("/api/v1/jira/issues/PAY-3", headers=people["ana"])).json()

    rename = await client.patch(
        f"/api/v1/tasks/{task['id']}", headers=people["ana"], json={"title": "Otro nombre"}
    )
    archive = await client.patch(
        f"/api/v1/tasks/{task['id']}", headers=people["ana"], json={"archived": True}
    )

    assert rename.status_code == 422
    assert archive.status_code == 200


async def test_usable_tasks_hide_jira_without_connection(client: AsyncClient, people: dict) -> None:
    mine = await connect(client, people["ana"])
    with respx.mock:
        respx.get(f"{SITE}/rest/api/3/issue/PAY-4").respond(json=issue(4))
        await client.get("/api/v1/jira/issues/PAY-4", headers=people["ana"])
    await client.post("/api/v1/tasks", headers=people["ana"], json={"title": "Manual"})

    def titles(response: Response) -> set[str]:
        return {task["title"] for task in response.json()["items"]}

    connected = await client.get("/api/v1/tasks?usable=true", headers=people["ana"])
    without = await client.get("/api/v1/tasks?usable=true", headers=people["beto"])
    everything = await client.get("/api/v1/tasks", headers=people["beto"])
    await client.delete(f"/api/v1/jira/connections/{mine['id']}", headers=people["ana"])
    after_disconnect = await client.get("/api/v1/tasks?usable=true", headers=people["ana"])

    assert titles(connected) == {"Issue 4", "Manual"}
    assert titles(without) == {"Manual"}
    assert titles(everything) == {"Issue 4", "Manual"}
    assert titles(after_disconnect) == {"Manual"}
