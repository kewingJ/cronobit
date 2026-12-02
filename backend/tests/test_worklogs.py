import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import respx
from cryptography.fernet import Fernet
from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Integration, IntegrationStatus, Job, JobStatus, Role, Task, TimeEntry
from app.worker import runner
from app.worker.jobs import jira as jira_jobs
from tests.factories import TEST_SECRET, headers_for, make_member, make_org

SITE = "https://acme.atlassian.net"
# Relative to today: /jira/pending only looks at the last 30 days, so a fixed date expires.
T0 = (datetime.now(UTC) - timedelta(days=1)).replace(hour=15, minute=0, second=0, microsecond=0)


def issue(key: str, number: int, category: str = "new", status: str = "To Do") -> dict:
    return {
        "id": str(10000 + number),
        "key": key,
        "fields": {
            "summary": f"Issue {key}",
            "project": {"key": key.split("-")[0], "name": "Pagos"},
            "issuetype": {"name": "Task"},
            "status": {"name": status, "statusCategory": {"key": category}},
        },
    }


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    settings = Settings(
        app_mode="local",
        jwt_secret=TEST_SECRET,
        log_json=False,
        encryption_key=Fernet.generate_key().decode(),
    )
    # Jobs read settings like the worker process does.
    monkeypatch.setattr(jira_jobs, "get_settings", lambda: settings)
    return settings


@pytest.fixture
async def ana(session: AsyncSession) -> dict[str, str]:
    org = await make_org(session, "Equipo")
    user, _ = await make_member(session, org, Role.MEMBER)
    return headers_for(user, org)


def factory_for(session: AsyncSession) -> Any:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncSession]:
        yield session

    return factory


async def run_jobs(session: AsyncSession) -> int:
    return await runner.process_batch(factory_for(session))


async def setup_jira(client: AsyncClient, headers: dict, *keys: str) -> dict[str, str]:
    """Connects Jira and resolves the issues; returns {key: task_id}."""
    tasks = {}
    with respx.mock:
        respx.get(f"{SITE}/rest/api/3/myself").respond(
            json={"accountId": "a", "displayName": "Ana"}
        )
        await client.post(
            "/api/v1/jira/connections",
            headers=headers,
            json={"site_url": SITE, "email": "ana@acme.com", "api_token": "token-123456789"},
        )
        for number, key in enumerate(keys, start=1):
            respx.get(f"{SITE}/rest/api/3/issue/{key}").respond(json=issue(key, number))
            tasks[key] = (await client.get(f"/api/v1/jira/issues/{key}", headers=headers)).json()[
                "id"
            ]
    return tasks


async def entry(
    client: AsyncClient, headers: dict, task_id: str | None, minutes: int = 30, note: str = ""
) -> dict:
    response = await client.post(
        "/api/v1/time-entries",
        headers=headers,
        json={
            "started_at": T0.isoformat(),
            "ended_at": (T0 + timedelta(minutes=minutes)).isoformat(),
            "task_id": task_id,
            "description": note,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def push(client: AsyncClient, headers: dict, *ids: str) -> dict:
    response = await client.post(
        "/api/v1/jira/push", headers=headers, json={"entry_ids": list(ids)}
    )
    assert response.status_code == 200, response.text
    return response.json()


async def test_entries_on_jira_tasks_wait_for_review(
    client: AsyncClient, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1")
    manual = await client.post("/api/v1/tasks", headers=ana, json={"title": "Manual"})

    linked = await entry(client, ana, tasks["PAY-1"])
    plain = await entry(client, ana, manual.json()["id"])
    pending = await client.get("/api/v1/jira/pending", headers=ana)

    assert linked["jira_sync_status"] == "pending"
    assert plain["jira_sync_status"] == "none"
    assert [e["id"] for e in pending.json()] == [linked["id"]]


async def test_push_sends_worklog_with_note_as_comment(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1")
    sent = await entry(client, ana, tasks["PAY-1"], minutes=30, note="pasarela de pago")

    result = await push(client, ana, sent["id"])
    with respx.mock:
        route = respx.post(f"{SITE}/rest/api/3/issue/PAY-1/worklog").respond(
            201, json={"id": "900"}
        )
        await run_jobs(session)

    stored = await session.get(TimeEntry, sent["id"])
    body = json.loads(route.calls.last.request.read())
    assert result == {"queued": 1, "skipped": 0}
    assert route.calls.last.request.url.params["adjustEstimate"] == "leave"
    assert body["timeSpentSeconds"] == 1800
    assert body["started"] == T0.strftime("%Y-%m-%dT%H:%M:%S.000+0000")
    assert body["comment"]["content"][0]["content"][0]["text"] == "pasarela de pago"
    assert stored is not None
    assert (stored.jira_sync_status, stored.jira_worklog_id) == ("synced", "900")


async def test_retries_never_duplicate_a_worklog(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1")
    sent = await entry(client, ana, tasks["PAY-1"])

    await push(client, ana, sent["id"])
    again = await push(client, ana, sent["id"])  # already queued: nothing new
    session.add(Job(type="push_worklog", payload={"entry_id": sent["id"]}))  # stray duplicate
    await session.flush()
    with respx.mock:
        route = respx.post(f"{SITE}/rest/api/3/issue/PAY-1/worklog").respond(201, json={"id": "9"})
        await run_jobs(session)

    assert again == {"queued": 0, "skipped": 0}
    assert route.call_count == 1


async def test_editing_a_sent_entry_updates_the_same_worklog(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1")
    sent = await entry(client, ana, tasks["PAY-1"])
    await push(client, ana, sent["id"])
    with respx.mock:
        respx.post(f"{SITE}/rest/api/3/issue/PAY-1/worklog").respond(201, json={"id": "900"})
        await run_jobs(session)

    edited = await client.patch(
        f"/api/v1/time-entries/{sent['id']}", headers=ana, json={"description": "ajuste"}
    )
    await push(client, ana, sent["id"])
    with respx.mock:
        update = respx.put(f"{SITE}/rest/api/3/issue/PAY-1/worklog/900").respond(200, json={})
        await run_jobs(session)

    assert edited.json()["jira_sync_status"] == "pending"
    assert update.call_count == 1


async def test_moving_to_another_issue_replaces_the_worklog(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1", "PAY-2")
    sent = await entry(client, ana, tasks["PAY-1"])
    await push(client, ana, sent["id"])
    with respx.mock:
        respx.post(f"{SITE}/rest/api/3/issue/PAY-1/worklog").respond(201, json={"id": "900"})
        await run_jobs(session)

    await client.patch(
        f"/api/v1/time-entries/{sent['id']}", headers=ana, json={"task_id": tasks["PAY-2"]}
    )
    await push(client, ana, sent["id"])
    with respx.mock:
        removed = respx.delete(f"{SITE}/rest/api/3/issue/PAY-1/worklog/900").respond(204)
        added = respx.post(f"{SITE}/rest/api/3/issue/PAY-2/worklog").respond(
            201, json={"id": "901"}
        )
        await run_jobs(session)

    stored = await session.get(TimeEntry, sent["id"])
    assert removed.called and added.called
    assert stored is not None and (stored.jira_issue_key, stored.jira_worklog_id) == (
        "PAY-2",
        "901",
    )


async def test_deleting_a_sent_entry_deletes_the_worklog(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1")
    sent = await entry(client, ana, tasks["PAY-1"])
    await push(client, ana, sent["id"])
    with respx.mock:
        respx.post(f"{SITE}/rest/api/3/issue/PAY-1/worklog").respond(201, json={"id": "900"})
        await run_jobs(session)

    await client.delete(f"/api/v1/time-entries/{sent['id']}", headers=ana)
    with respx.mock:
        removed = respx.delete(f"{SITE}/rest/api/3/issue/PAY-1/worklog/900").respond(204)
        await run_jobs(session)

    stored = await session.get(TimeEntry, sent["id"])
    assert removed.call_count == 1
    assert stored is not None and stored.jira_worklog_id is None


async def test_under_a_minute_is_skipped(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1")
    short = await client.post(
        "/api/v1/time-entries",
        headers=ana,
        json={
            "started_at": T0.isoformat(),
            "ended_at": (T0 + timedelta(seconds=40)).isoformat(),
            "task_id": tasks["PAY-1"],
        },
    )

    result = await push(client, ana, short.json()["id"])

    stored = await session.get(TimeEntry, short.json()["id"])
    assert result == {"queued": 0, "skipped": 1}
    assert stored is not None and stored.jira_sync_status == "skipped"


async def test_rate_limit_waits_without_spending_attempts(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1")
    sent = await entry(client, ana, tasks["PAY-1"])
    await push(client, ana, sent["id"])

    with respx.mock:
        respx.post(f"{SITE}/rest/api/3/issue/PAY-1/worklog").respond(
            429, headers={"Retry-After": "90"}
        )
        await run_jobs(session)

    job = await session.scalar(select(Job).where(Job.type == "push_worklog"))
    stored = await session.get(TimeEntry, sent["id"])
    assert job is not None and job.status == JobStatus.QUEUED and job.attempts == 0
    assert job.run_after > datetime.now(UTC) + timedelta(seconds=60)
    assert stored is not None and stored.jira_sync_status == "queued"


async def test_rejected_token_marks_error_and_reconnect(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1")
    sent = await entry(client, ana, tasks["PAY-1"])
    await push(client, ana, sent["id"])

    with respx.mock:
        respx.post(f"{SITE}/rest/api/3/issue/PAY-1/worklog").respond(401)
        await run_jobs(session)

    stored = await session.get(TimeEntry, sent["id"])
    integration = await session.scalar(select(Integration))
    assert stored is not None and stored.jira_sync_status == "error"
    assert "token" in (stored.jira_last_error or "")
    assert integration is not None and integration.status == IntegrationStatus.REAUTH_REQUIRED


async def test_push_requires_connection(client: AsyncClient, ana: dict, settings: Settings) -> None:
    response = await client.post(
        "/api/v1/jira/push",
        headers=ana,
        json={"entry_ids": ["01a1150c-0000-7000-8000-000000000001"]},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "jira_not_connected"


async def test_transitions_follow_the_issue_workflow(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    await setup_jira(client, ana, "PAY-1")
    workflow = {
        "transitions": [
            {
                "id": "21",
                "name": "Iniciar",
                "to": {"name": "En curso", "statusCategory": {"key": "indeterminate"}},
            },
            {
                "id": "31",
                "name": "Finalizar",
                "to": {"name": "Listo", "statusCategory": {"key": "done"}},
            },
        ]
    }

    with respx.mock:
        respx.get(f"{SITE}/rest/api/3/issue/PAY-1/transitions").respond(json=workflow)
        moved = respx.post(f"{SITE}/rest/api/3/issue/PAY-1/transitions").respond(204)
        respx.get(f"{SITE}/rest/api/3/issue/PAY-1").respond(
            json=issue("PAY-1", 1, "indeterminate", "En curso")
        )
        options = await client.get("/api/v1/jira/issues/PAY-1/transitions", headers=ana)
        task = await client.post(
            "/api/v1/jira/issues/PAY-1/transitions", headers=ana, json={"transition_id": "21"}
        )

    assert [t["to_status"] for t in options.json()] == ["En curso", "Listo"]
    assert json.loads(moved.calls.last.request.read()) == {"transition": {"id": "21"}}
    assert task.json()["status"] == "En curso"


async def test_auto_in_progress_when_enabled(
    client: AsyncClient, session: AsyncSession, settings: Settings, ana: dict
) -> None:
    tasks = await setup_jira(client, ana, "PAY-1")
    off = await client.post(
        "/api/v1/time-entries/start", headers=ana, json={"task_id": tasks["PAY-1"]}
    )
    jobs_when_off = await session.scalar(select(Job).where(Job.type == "start_jira_issue"))
    await client.post("/api/v1/time-entries/current/stop", headers=ana, json={})

    me = await client.patch("/api/v1/me", headers=ana, json={"jira_auto_in_progress": True})
    await client.post("/api/v1/time-entries/start", headers=ana, json={"task_id": tasks["PAY-1"]})
    with respx.mock:
        respx.get(f"{SITE}/rest/api/3/issue/PAY-1").mock(
            side_effect=[
                Response(200, json=issue("PAY-1", 1)),
                Response(200, json=issue("PAY-1", 1, "indeterminate", "En curso")),
            ]
        )
        respx.get(f"{SITE}/rest/api/3/issue/PAY-1/transitions").respond(
            json={
                "transitions": [
                    {
                        "id": "21",
                        "name": "Iniciar",
                        "to": {"name": "En curso", "statusCategory": {"key": "indeterminate"}},
                    }
                ]
            }
        )
        moved = respx.post(f"{SITE}/rest/api/3/issue/PAY-1/transitions").respond(204)
        await run_jobs(session)

    task = await session.get(Task, tasks["PAY-1"])
    assert off.status_code == 201 and jobs_when_off is None
    assert me.json()["jira_auto_in_progress"] is True
    assert moved.call_count == 1
    assert task is not None and task.status == "En curso"
