from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.ids import new_id
from app.models import Role
from tests.factories import headers_for, make_member, make_org

T0 = datetime(2026, 10, 6, 15, 0, tzinfo=UTC)


def iso(moment: datetime) -> str:
    return moment.isoformat()


@pytest.fixture
async def people(session: AsyncSession) -> dict[str, dict[str, str]]:
    org = await make_org(session, "Equipo")
    other = await make_org(session, "Otra")
    ana, _ = await make_member(session, org, Role.MEMBER)
    beto, _ = await make_member(session, org, Role.MEMBER)
    manager, _ = await make_member(session, org, Role.MANAGER)
    admin, _ = await make_member(session, org, Role.ADMIN)
    outsider, _ = await make_member(session, other, Role.OWNER)
    return {
        "ana": headers_for(ana, org),
        "beto": headers_for(beto, org),
        "manager": headers_for(manager, org),
        "admin": headers_for(admin, org),
        "outsider": headers_for(outsider, other),
        "beto_id": {"id": str(beto.id)},
    }


async def start(client: AsyncClient, headers: dict, at: datetime, **fields: object) -> dict:
    response = await client.post(
        "/api/v1/time-entries/start",
        headers=headers,
        json={"id": str(new_id()), "started_at": iso(at), **fields},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_start_and_stop(client: AsyncClient, people: dict) -> None:
    entry = await start(client, people["ana"], T0, description="  Revisar PR  ")

    current = await client.get("/api/v1/time-entries/current", headers=people["ana"])
    stopped = await client.post(
        "/api/v1/time-entries/current/stop",
        headers=people["ana"],
        json={"ended_at": iso(T0 + timedelta(minutes=30))},
    )
    after = await client.get("/api/v1/time-entries/current", headers=people["ana"])

    assert current.json()["id"] == entry["id"]
    assert entry["description"] == "Revisar PR"
    assert stopped.json()["duration_seconds"] == 1800
    assert after.json() is None


async def test_starting_while_running_stops_the_previous(client: AsyncClient, people: dict) -> None:
    first = await start(client, people["ana"], T0)
    second = await start(client, people["ana"], T0 + timedelta(minutes=20))

    previous = await client.get(f"/api/v1/time-entries/{first['id']}", headers=people["ana"])
    current = await client.get("/api/v1/time-entries/current", headers=people["ana"])

    assert previous.json()["ended_at"] == iso(T0 + timedelta(minutes=20)).replace("+00:00", "Z")
    assert current.json()["id"] == second["id"]


async def test_retrying_a_start_is_idempotent(client: AsyncClient, people: dict) -> None:
    body = {"id": str(new_id()), "started_at": iso(T0)}

    first = await client.post("/api/v1/time-entries/start", headers=people["ana"], json=body)
    again = await client.post("/api/v1/time-entries/start", headers=people["ana"], json=body)

    assert first.json()["id"] == again.json()["id"]


async def test_stop_without_running_timer(client: AsyncClient, people: dict) -> None:
    response = await client.post(
        "/api/v1/time-entries/current/stop", headers=people["ana"], json={}
    )

    assert response.status_code == 404


async def test_manual_entry_requires_end_after_start(client: AsyncClient, people: dict) -> None:
    response = await client.post(
        "/api/v1/time-entries",
        headers=people["ana"],
        json={"started_at": iso(T0), "ended_at": iso(T0 - timedelta(minutes=1))},
    )

    assert response.status_code == 422


async def test_patch_rejects_end_before_start(client: AsyncClient, people: dict) -> None:
    entry = await start(client, people["ana"], T0)

    response = await client.patch(
        f"/api/v1/time-entries/{entry['id']}",
        headers=people["ana"],
        json={"ended_at": iso(T0 - timedelta(hours=1))},
    )

    assert response.status_code == 422


async def test_entries_of_others_are_private(client: AsyncClient, people: dict) -> None:
    entry = await start(client, people["ana"], T0)
    path = f"/api/v1/time-entries/{entry['id']}"

    as_beto = await client.get(path, headers=people["beto"])
    beto_edit = await client.patch(path, headers=people["beto"], json={"description": "x"})
    as_outsider = await client.get(path, headers=people["outsider"])
    as_manager = await client.get(path, headers=people["manager"])
    manager_edit = await client.patch(path, headers=people["manager"], json={"description": "x"})
    admin_edit = await client.patch(path, headers=people["admin"], json={"description": "ok"})

    assert as_beto.status_code == 404
    assert beto_edit.status_code == 404
    assert as_outsider.status_code == 404
    assert as_manager.status_code == 200
    assert manager_edit.status_code == 404
    assert admin_edit.json()["description"] == "ok"


async def test_only_managers_list_other_people(client: AsyncClient, people: dict) -> None:
    await start(client, people["beto"], T0)
    beto_id = people["beto_id"]["id"]

    as_member = await client.get(f"/api/v1/time-entries?user_id={beto_id}", headers=people["ana"])
    as_manager = await client.get(
        f"/api/v1/time-entries?user_id={beto_id}", headers=people["manager"]
    )
    everyone = await client.get("/api/v1/time-entries?everyone=true", headers=people["manager"])

    assert as_member.status_code == 403
    assert len(as_manager.json()["items"]) == 1
    assert len(everyone.json()["items"]) == 1


async def test_list_is_most_recent_first_with_cursor(client: AsyncClient, people: dict) -> None:
    for hour in range(5):
        await client.post(
            "/api/v1/time-entries",
            headers=people["ana"],
            json={
                "started_at": iso(T0 + timedelta(hours=hour)),
                "ended_at": iso(T0 + timedelta(hours=hour, minutes=30)),
                "description": f"h{hour}",
            },
        )

    first = (await client.get("/api/v1/time-entries?limit=2", headers=people["ana"])).json()
    second = (
        await client.get(
            f"/api/v1/time-entries?limit=2&cursor={first['next_cursor']}", headers=people["ana"]
        )
    ).json()
    last = (
        await client.get(
            f"/api/v1/time-entries?limit=2&cursor={second['next_cursor']}", headers=people["ana"]
        )
    ).json()

    assert [e["description"] for e in first["items"]] == ["h4", "h3"]
    assert [e["description"] for e in second["items"]] == ["h2", "h1"]
    assert [e["description"] for e in last["items"]] == ["h0"]
    assert last["next_cursor"] is None


@pytest.mark.parametrize(
    ("tz", "inside", "outside"),
    [
        # Managua is UTC-6 all year.
        ("America/Managua", "2026-10-07T05:59:00Z", "2026-10-07T06:00:00Z"),
        # New York on its DST day (2026-03-08, 23 hours): starts 05:00Z (EST), ends 04:00Z (EDT).
        ("America/New_York", "2026-03-09T03:59:00Z", "2026-03-08T04:59:00Z"),
    ],
)
async def test_local_day_filter(
    client: AsyncClient, people: dict, tz: str, inside: str, outside: str
) -> None:
    day = "2026-10-06" if tz == "America/Managua" else "2026-03-08"
    for started, label in ((inside, "inside"), (outside, "outside")):
        start_at = datetime.fromisoformat(started)
        await client.post(
            "/api/v1/time-entries",
            headers=people["ana"],
            json={
                "started_at": iso(start_at),
                "ended_at": iso(start_at + timedelta(minutes=10)),
                "description": label,
            },
        )

    response = await client.get(f"/api/v1/time-entries?date={day}&tz={tz}", headers=people["ana"])

    assert [e["description"] for e in response.json()["items"]] == ["inside"]


async def test_unknown_time_zone(client: AsyncClient, people: dict) -> None:
    response = await client.get(
        "/api/v1/time-entries?date=2026-10-06&tz=Mars/Base", headers=people["ana"]
    )

    assert response.status_code == 422


async def test_tags_project_and_task(client: AsyncClient, people: dict) -> None:
    project = await client.post("/api/v1/projects", headers=people["manager"], json={"name": "P"})
    task = await client.post(
        "/api/v1/tasks",
        headers=people["ana"],
        json={"title": "T", "project_id": project.json()["id"]},
    )
    tag = await client.post("/api/v1/tags", headers=people["ana"], json={"name": "bug"})

    entry = await start(
        client, people["ana"], T0, task_id=task.json()["id"], tag_ids=[tag.json()["id"]]
    )
    by_tag = await client.get(
        f"/api/v1/time-entries?tag_id={tag.json()['id']}", headers=people["ana"]
    )

    assert entry["project_id"] == project.json()["id"]
    assert entry["task"] == {
        "id": task.json()["id"],
        "title": "T",
        "key": None,
        "url": None,
        "status": None,
        "status_category": None,
    }
    assert entry["project"]["name"] == "P"
    assert entry["tag_ids"] == [tag.json()["id"]]
    assert len(by_tag.json()["items"]) == 1


async def test_foreign_tag_is_rejected(client: AsyncClient, people: dict) -> None:
    tag = await client.post("/api/v1/tags", headers=people["outsider"], json={"name": "x"})

    response = await client.post(
        "/api/v1/time-entries/start",
        headers=people["ana"],
        json={"tag_ids": [tag.json()["id"]]},
    )

    assert response.status_code == 422


async def test_deleted_entries_disappear(client: AsyncClient, people: dict) -> None:
    entry = await start(client, people["ana"], T0)

    deleted = await client.delete(f"/api/v1/time-entries/{entry['id']}", headers=people["ana"])
    listed = await client.get("/api/v1/time-entries", headers=people["ana"])
    current = await client.get("/api/v1/time-entries/current", headers=people["ana"])

    assert deleted.status_code == 204
    assert listed.json()["items"] == []
    assert current.json() is None
