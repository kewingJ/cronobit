import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Role
from tests.factories import headers_for, make_member, make_org


@pytest.fixture
async def team(session: AsyncSession) -> dict[str, dict[str, str]]:
    org = await make_org(session, "Equipo")
    other = await make_org(session, "Otra")
    manager, _ = await make_member(session, org, Role.MANAGER)
    member, _ = await make_member(session, org, Role.MEMBER)
    outsider, _ = await make_member(session, other, Role.OWNER)
    return {
        "manager": headers_for(manager, org),
        "member": headers_for(member, org),
        "outsider": headers_for(outsider, other),
    }


async def test_manager_creates_and_lists_projects(client: AsyncClient, team: dict) -> None:
    created = await client.post(
        "/api/v1/projects",
        headers=team["manager"],
        json={"name": "Pagos", "color": "#0e6b4f", "jira_project_key": "PAY"},
    )

    assert created.status_code == 201
    assert created.json()["color"] == "#0E6B4F"
    listed = await client.get("/api/v1/projects", headers=team["member"])
    assert [p["name"] for p in listed.json()["items"]] == ["Pagos"]


async def test_member_cannot_create_projects(client: AsyncClient, team: dict) -> None:
    response = await client.post("/api/v1/projects", headers=team["member"], json={"name": "X"})

    assert response.status_code == 403


async def test_duplicate_project_name_is_conflict(client: AsyncClient, team: dict) -> None:
    await client.post("/api/v1/projects", headers=team["manager"], json={"name": "Pagos"})

    response = await client.post(
        "/api/v1/projects", headers=team["manager"], json={"name": "Pagos"}
    )

    assert response.status_code == 409


async def test_projects_of_other_org_are_not_found(client: AsyncClient, team: dict) -> None:
    created = await client.post("/api/v1/projects", headers=team["manager"], json={"name": "P"})
    project_id = created.json()["id"]

    read = await client.get(f"/api/v1/projects/{project_id}", headers=team["outsider"])
    edit = await client.patch(
        f"/api/v1/projects/{project_id}", headers=team["outsider"], json={"name": "Hack"}
    )
    listed = await client.get("/api/v1/projects", headers=team["outsider"])

    assert read.status_code == 404
    assert edit.status_code == 404
    assert listed.json()["items"] == []


async def test_archived_projects_are_hidden_by_default(client: AsyncClient, team: dict) -> None:
    created = await client.post("/api/v1/projects", headers=team["manager"], json={"name": "Old"})
    await client.patch(
        f"/api/v1/projects/{created.json()['id']}",
        headers=team["manager"],
        json={"archived": True},
    )

    active = await client.get("/api/v1/projects", headers=team["member"])
    archived = await client.get("/api/v1/projects?archived=true", headers=team["member"])

    assert active.json()["items"] == []
    assert len(archived.json()["items"]) == 1


async def test_pagination_and_search(client: AsyncClient, team: dict) -> None:
    for name in ["Alfa", "Beta", "Gama", "Delta", "Épsilon"]:
        await client.post("/api/v1/projects", headers=team["manager"], json={"name": name})

    first = (await client.get("/api/v1/projects?limit=2", headers=team["member"])).json()
    second = (
        await client.get(
            f"/api/v1/projects?limit=2&cursor={first['next_cursor']}", headers=team["member"]
        )
    ).json()
    search = (await client.get("/api/v1/projects?q=ta", headers=team["member"])).json()

    assert [p["name"] for p in first["items"]] == ["Alfa", "Beta"]
    assert [p["name"] for p in second["items"]] == ["Delta", "Gama"]
    assert {p["name"] for p in search["items"]} == {"Beta", "Delta"}


async def test_search_treats_wildcards_literally(client: AsyncClient, team: dict) -> None:
    await client.post("/api/v1/projects", headers=team["manager"], json={"name": "Alfa"})

    response = await client.get("/api/v1/projects?q=%25", headers=team["member"])

    assert response.json()["items"] == []


async def test_invalid_cursor_is_rejected(client: AsyncClient, team: dict) -> None:
    response = await client.get("/api/v1/projects?cursor=nope", headers=team["member"])

    assert response.status_code == 422


async def test_member_creates_task_in_project(client: AsyncClient, team: dict) -> None:
    project = await client.post("/api/v1/projects", headers=team["manager"], json={"name": "P"})

    task = await client.post(
        "/api/v1/tasks",
        headers=team["member"],
        json={"title": "Revisar PR", "project_id": project.json()["id"]},
    )
    by_project = await client.get(
        f"/api/v1/tasks?project_id={project.json()['id']}", headers=team["member"]
    )

    assert task.status_code == 201
    assert task.json()["source"] == "manual"
    assert len(by_project.json()["items"]) == 1


async def test_task_cannot_point_to_project_of_other_org(client: AsyncClient, team: dict) -> None:
    foreign = await client.post(
        "/api/v1/projects", headers=team["outsider"], json={"name": "Ajeno"}
    )

    response = await client.post(
        "/api/v1/tasks",
        headers=team["member"],
        json={"title": "X", "project_id": foreign.json()["id"]},
    )

    assert response.status_code == 422


async def test_tags_are_unique_per_org(client: AsyncClient, team: dict) -> None:
    first = await client.post("/api/v1/tags", headers=team["member"], json={"name": "bug"})
    duplicate = await client.post("/api/v1/tags", headers=team["member"], json={"name": "bug"})
    other_org = await client.post("/api/v1/tags", headers=team["outsider"], json={"name": "bug"})

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert other_org.status_code == 201


async def test_only_managers_delete_tags(client: AsyncClient, team: dict) -> None:
    tag = await client.post("/api/v1/tags", headers=team["member"], json={"name": "qa"})
    tag_id = tag.json()["id"]

    denied = await client.delete(f"/api/v1/tags/{tag_id}", headers=team["member"])
    deleted = await client.delete(f"/api/v1/tags/{tag_id}", headers=team["manager"])

    assert denied.status_code == 403
    assert deleted.status_code == 204
