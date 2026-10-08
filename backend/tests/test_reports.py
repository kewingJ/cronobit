import csv
import io
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Role, TimeEntry, User
from app.services.reports import period, safe_cell, split_by_day
from tests.factories import headers_for, make_member, make_org

MANAGUA = "America/Managua"


@pytest.fixture
async def team(session: AsyncSession) -> dict:
    org = await make_org(session, "Equipo")
    ana, _ = await make_member(session, org, Role.MEMBER, name="Ana")
    beto, _ = await make_member(session, org, Role.MEMBER, name="Beto")
    boss, _ = await make_member(session, org, Role.MANAGER, name="Jefa")
    ana.timezone = beto.timezone = boss.timezone = MANAGUA
    await session.flush()
    return {
        "ana": headers_for(ana, org),
        "beto": headers_for(beto, org),
        "boss": headers_for(boss, org),
        "ana_user": ana,
    }


async def add(
    client: AsyncClient, headers: dict, start: str, minutes: int, **extra: object
) -> dict:
    begin = datetime.fromisoformat(start)
    response = await client.post(
        "/api/v1/time-entries",
        headers=headers,
        json={
            "started_at": begin.isoformat(),
            "ended_at": (begin + timedelta(minutes=minutes)).isoformat(),
            **extra,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_entry_crossing_midnight_is_split_between_days() -> None:
    span = period(date(2026, 10, 5), date(2026, 10, 6), MANAGUA)
    # 23:00 → 01:00 local (Managua is UTC-6).
    entry = TimeEntry(
        started_at=datetime(2026, 10, 6, 5, 0, tzinfo=UTC),
        ended_at=datetime(2026, 10, 6, 7, 0, tzinfo=UTC),
    )

    assert split_by_day(entry, span, datetime.now(UTC)) == {
        date(2026, 10, 5): 3600,
        date(2026, 10, 6): 3600,
    }


def test_entry_is_clipped_to_the_period() -> None:
    span = period(date(2026, 10, 6), date(2026, 10, 6), MANAGUA)
    entry = TimeEntry(
        started_at=datetime(2026, 10, 7, 5, 0, tzinfo=UTC),  # 23:00 on the 6th
        ended_at=datetime(2026, 10, 7, 8, 0, tzinfo=UTC),  # 02:00 on the 7th
    )

    assert split_by_day(entry, span, datetime.now(UTC)) == {date(2026, 10, 6): 3600}


def test_dst_day_has_23_hours() -> None:
    span = period(date(2026, 3, 8), date(2026, 3, 8), "America/New_York")

    assert span.end - span.start == timedelta(hours=23)
    assert span.start == datetime(2026, 3, 8, 0, 0, tzinfo=ZoneInfo("America/New_York"))


async def test_summary_by_project_and_days(client: AsyncClient, team: dict) -> None:
    pay = await client.post("/api/v1/projects", headers=team["boss"], json={"name": "Pagos"})
    await add(client, team["ana"], "2026-10-06T15:00:00+00:00", 90, project_id=pay.json()["id"])
    await add(client, team["ana"], "2026-10-07T15:00:00+00:00", 30)

    response = await client.get(
        "/api/v1/reports/summary?from=2026-10-06&to=2026-10-07&group_by=project",
        headers=team["ana"],
    )

    body = response.json()
    assert body["total_seconds"] == 7200
    assert [(r["label"], r["seconds"]) for r in body["rows"]] == [
        ("Pagos", 5400),
        ("Sin asignar", 1800),
    ]
    assert [d["seconds"] for d in body["days"]] == [5400, 1800]


async def test_members_only_see_their_own_time(client: AsyncClient, team: dict) -> None:
    await add(client, team["ana"], "2026-10-06T15:00:00+00:00", 60)
    await add(client, team["beto"], "2026-10-06T15:00:00+00:00", 30)
    query = "from=2026-10-06&to=2026-10-06&group_by=user"

    mine = await client.get(f"/api/v1/reports/summary?{query}", headers=team["beto"])
    everyone_member = await client.get(
        f"/api/v1/reports/summary?{query}&everyone=true", headers=team["beto"]
    )
    everyone_boss = await client.get(
        f"/api/v1/reports/summary?{query}&everyone=true", headers=team["boss"]
    )

    assert mine.json()["total_seconds"] == 1800
    assert everyone_member.status_code == 403
    assert [(r["label"], r["seconds"]) for r in everyone_boss.json()["rows"]] == [
        ("Ana", 3600),
        ("Beto", 1800),
    ]


async def test_summary_by_tag_counts_each_tag(client: AsyncClient, team: dict) -> None:
    bug = await client.post("/api/v1/tags", headers=team["ana"], json={"name": "bug"})
    qa = await client.post("/api/v1/tags", headers=team["ana"], json={"name": "qa"})
    await add(
        client,
        team["ana"],
        "2026-10-06T15:00:00+00:00",
        60,
        tag_ids=[bug.json()["id"], qa.json()["id"]],
    )

    response = await client.get(
        "/api/v1/reports/summary?from=2026-10-06&to=2026-10-06&group_by=tag", headers=team["ana"]
    )

    assert {r["label"]: r["seconds"] for r in response.json()["rows"]} == {"bug": 3600, "qa": 3600}


async def test_range_validation(client: AsyncClient, team: dict) -> None:
    backwards = await client.get(
        "/api/v1/reports/summary?from=2026-10-07&to=2026-10-06", headers=team["ana"]
    )
    too_long = await client.get(
        "/api/v1/reports/summary?from=2025-01-01&to=2026-12-31", headers=team["ana"]
    )

    assert backwards.status_code == 422
    assert too_long.status_code == 422


async def test_csv_export_in_the_users_language(
    client: AsyncClient, session: AsyncSession, team: dict
) -> None:
    await add(client, team["ana"], "2026-10-06T15:00:00+00:00", 90, description="Revisión, PR")
    user: User = team["ana_user"]

    spanish = await client.get(
        "/api/v1/reports/export.csv?from=2026-10-06&to=2026-10-06", headers=team["ana"]
    )
    user.locale = "en"
    await session.flush()
    english = await client.get(
        "/api/v1/reports/export.csv?from=2026-10-06&to=2026-10-06", headers=team["ana"]
    )

    rows = list(csv.reader(io.StringIO(spanish.text.lstrip("﻿"))))
    assert spanish.headers["content-type"].startswith("text/csv")
    assert "cronobit-2026-10-06_2026-10-06.csv" in spanish.headers["content-disposition"]
    assert rows[0][:4] == ["Fecha", "Inicio", "Fin", "Duración"]
    assert rows[1][:5] == ["2026-10-06", "09:00", "10:30", "1:30:00", "1.50"]
    assert rows[1][9] == "Revisión, PR"
    assert english.text.lstrip("﻿").startswith("Date,Start,End")


async def test_csv_neutralizes_formulas(client: AsyncClient, team: dict) -> None:
    await add(client, team["ana"], "2026-10-06T15:00:00+00:00", 30, description="=1+1")
    await add(client, team["ana"], "2026-10-06T16:00:00+00:00", 30, description="-fix menor")

    response = await client.get(
        "/api/v1/reports/export.csv?from=2026-10-06&to=2026-10-06", headers=team["ana"]
    )

    rows = list(csv.reader(io.StringIO(response.text.lstrip("\ufeff"))))
    assert [row[9] for row in rows[1:]] == ["'=1+1", "'-fix menor"]


def test_safe_cell_keeps_normal_text() -> None:
    assert safe_cell("Revisión de PR") == "Revisión de PR"
    assert safe_cell("@ana") == "'@ana"
    assert safe_cell("") == ""
