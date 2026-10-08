from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.ids import new_id
from app.models import Role
from tests.factories import headers_for, make_member, make_org

T0 = datetime(2026, 10, 6, 15, 0, tzinfo=UTC)


def op(kind: str, entity_id: str, at: datetime, **payload: object) -> dict:
    return {
        "op_id": str(new_id()),
        "op": kind,
        "entity_id": entity_id,
        "payload": payload,
        "client_updated_at": at.isoformat(),
    }


@pytest.fixture
async def headers(session: AsyncSession) -> dict[str, str]:
    org = await make_org(session)
    user, _ = await make_member(session, org, Role.MEMBER)
    return headers_for(user, org)


async def sync(client: AsyncClient, headers: dict, *ops: dict) -> dict:
    response = await client.post("/api/v1/sync/batch", headers=headers, json={"ops": list(ops)})
    assert response.status_code == 200, response.text
    return response.json()


async def test_offline_session_is_replayed_in_order(client: AsyncClient, headers: dict) -> None:
    a, b = str(new_id()), str(new_id())
    t10, t25 = T0 + timedelta(minutes=10), T0 + timedelta(minutes=25)

    result = await sync(
        client,
        headers,
        op("start", a, T0, started_at=T0.isoformat(), description="A"),
        op("update", a, T0 + timedelta(minutes=1), description="A editada"),
        op("start", b, t10, started_at=t10.isoformat()),
        op("stop", b, t25, ended_at=t25.isoformat()),
    )

    statuses = [r["status"] for r in result["results"]]
    first = result["results"][0]["entity"]
    assert statuses == ["applied"] * 4
    assert first["description"] == "A editada"
    assert first["duration_seconds"] == 600  # stopped when B started
    assert result["results"][3]["entity"]["duration_seconds"] == 900
    assert result["current"] is None


async def test_same_op_id_twice_is_not_duplicated(client: AsyncClient, headers: dict) -> None:
    entity = str(new_id())
    create = op(
        "create",
        entity,
        T0,
        started_at=T0.isoformat(),
        ended_at=(T0 + timedelta(minutes=5)).isoformat(),
    )

    await sync(client, headers, create)
    retry = await sync(client, headers, create)
    listed = await client.get("/api/v1/time-entries", headers=headers)

    assert retry["results"][0]["status"] == "duplicate"
    assert len(listed.json()["items"]) == 1


async def test_last_write_wins_between_devices(client: AsyncClient, headers: dict) -> None:
    entity = str(new_id())
    await sync(
        client,
        headers,
        op(
            "create",
            entity,
            T0,
            started_at=T0.isoformat(),
            ended_at=(T0 + timedelta(hours=1)).isoformat(),
        ),
    )

    # Device B edits at 10:05 and syncs first; device A edited at 10:02 but syncs later.
    newer = await sync(
        client, headers, op("update", entity, T0 + timedelta(minutes=5), description="B")
    )
    older = await sync(
        client, headers, op("update", entity, T0 + timedelta(minutes=2), description="A")
    )

    assert newer["results"][0]["status"] == "applied"
    assert older["results"][0]["status"] == "stale"
    assert older["results"][0]["entity"]["description"] == "B"


async def test_late_start_from_other_device_does_not_stop_the_newer_one(
    client: AsyncClient, headers: dict
) -> None:
    online, offline = str(new_id()), str(new_id())
    newer_start = T0 + timedelta(minutes=30)
    await sync(
        client, headers, op("start", online, newer_start, started_at=newer_start.isoformat())
    )

    late = await sync(client, headers, op("start", offline, T0, started_at=T0.isoformat()))

    assert late["results"][0]["entity"]["ended_at"].startswith("2026-10-06T15:30")
    assert late["current"]["id"] == online


async def test_one_rejected_op_does_not_break_the_batch(client: AsyncClient, headers: dict) -> None:
    good, missing = str(new_id()), str(new_id())

    result = await sync(
        client,
        headers,
        op("update", missing, T0, description="nope"),
        op("start", good, T0, started_at=T0.isoformat()),
        op("create", str(new_id()), T0, started_at=T0.isoformat(), ended_at=T0.isoformat()),
    )

    assert [r["status"] for r in result["results"]] == ["error", "applied", "error"]
    assert result["results"][0]["error"]["code"] == "not_found"
    assert result["results"][2]["error"]["code"] == "validation_failed"
    assert result["current"]["id"] == good


async def test_rejected_op_is_remembered(client: AsyncClient, headers: dict) -> None:
    bad = op("update", str(new_id()), T0, description="nope")

    await sync(client, headers, bad)
    again = await sync(client, headers, bad)

    assert again["results"][0]["status"] == "duplicate"
    assert again["results"][0]["error"]["code"] == "not_found"


async def test_delete_and_stop_of_deleted_entry(client: AsyncClient, headers: dict) -> None:
    entity = str(new_id())

    result = await sync(
        client,
        headers,
        op("start", entity, T0, started_at=T0.isoformat()),
        op("delete", entity, T0 + timedelta(minutes=1)),
        op("stop", entity, T0 + timedelta(minutes=2)),
    )

    assert [r["status"] for r in result["results"]] == ["applied", "applied", "stale"]
    assert result["current"] is None


async def test_cannot_touch_entries_of_other_users(
    client: AsyncClient, session: AsyncSession, headers: dict
) -> None:
    org = await make_org(session, "Otra")
    other, _ = await make_member(session, org, Role.OWNER)
    other_headers = headers_for(other, org)
    entity = str(new_id())
    await sync(client, other_headers, op("start", entity, T0, started_at=T0.isoformat()))

    result = await sync(client, headers, op("update", entity, T0, description="hack"))
    reuse_id = await sync(client, headers, op("start", entity, T0, started_at=T0.isoformat()))

    assert result["results"][0]["error"]["code"] == "not_found"
    assert reuse_id["results"][0]["error"]["code"] == "conflict"
