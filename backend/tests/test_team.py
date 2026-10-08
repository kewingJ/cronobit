from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Invitation, Membership, Organization, Role, User
from tests.factories import PASSWORD, headers_for, make_member, make_org


@pytest.fixture
async def org(session: AsyncSession) -> Organization:
    return await make_org(session, "Equipo")


async def invite(client: AsyncClient, headers: dict, email: str, role: str = "member") -> str:
    response = await client.post(
        "/api/v1/invitations", headers=headers, json={"email": email, "role": role}
    )
    assert response.status_code == 201, response.text
    return urlparse(response.json()["link"]).path.rsplit("/", 1)[-1]


async def test_create_org_makes_caller_owner(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    user, _ = await make_member(session, org)

    created = await client.post(
        "/api/v1/orgs", headers=headers_for(user, org), json={"name": "Nueva"}
    )
    listed = await client.get("/api/v1/orgs", headers=headers_for(user, org))

    assert created.json()["role"] == "owner"
    assert {o["name"] for o in listed.json()} == {"Equipo", "Nueva"}


async def test_members_are_listed_for_any_member(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    await make_member(session, org, Role.OWNER, name="Ana")
    member, _ = await make_member(session, org, Role.MEMBER, name="Beto")

    response = await client.get("/api/v1/members", headers=headers_for(member, org))

    assert [m["name"] for m in response.json()] == ["Ana", "Beto"]


async def test_admin_changes_role_but_not_owner(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    _, owner_membership = await make_member(session, org, Role.OWNER)
    admin, _ = await make_member(session, org, Role.ADMIN)
    _, member_membership = await make_member(session, org, Role.MEMBER)
    headers = headers_for(admin, org)

    promote = await client.patch(
        f"/api/v1/members/{member_membership.id}", headers=headers, json={"role": "manager"}
    )
    to_owner = await client.patch(
        f"/api/v1/members/{member_membership.id}", headers=headers, json={"role": "owner"}
    )
    touch_owner = await client.patch(
        f"/api/v1/members/{owner_membership.id}", headers=headers, json={"role": "member"}
    )

    assert promote.json()["role"] == "manager"
    assert to_owner.status_code == 403
    assert touch_owner.status_code == 403


async def test_last_owner_cannot_be_demoted(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    owner, membership = await make_member(session, org, Role.OWNER)

    demote = await client.patch(
        f"/api/v1/members/{membership.id}",
        headers=headers_for(owner, org),
        json={"role": "admin"},
    )
    deactivate = await client.patch(
        f"/api/v1/members/{membership.id}",
        headers=headers_for(owner, org),
        json={"active": False},
    )

    assert demote.status_code == 409
    assert deactivate.status_code == 409
    # Clients translate the reason; the message is only for logs and API users.
    assert demote.json()["error"]["details"] == {"reason": "last_owner"}


async def test_member_cannot_invite(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    member, _ = await make_member(session, org, Role.MEMBER)

    response = await client.post(
        "/api/v1/invitations", headers=headers_for(member, org), json={"email": "x@y.io"}
    )

    assert response.status_code == 403


async def test_admin_cannot_invite_owner(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    admin, _ = await make_member(session, org, Role.ADMIN)

    response = await client.post(
        "/api/v1/invitations",
        headers=headers_for(admin, org),
        json={"email": "x@y.io", "role": "owner"},
    )

    assert response.status_code == 403


async def test_new_person_accepts_and_is_signed_in(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    owner, _ = await make_member(session, org, Role.OWNER)
    token = await invite(client, headers_for(owner, org), "beto@empresa.local", "manager")

    preview = await client.get(f"/api/v1/invitations/by-token/{token}")
    accepted = await client.post(
        f"/api/v1/invitations/by-token/{token}/accept",
        json={"name": "Beto", "password": "una-clave-larga"},
    )
    me = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {accepted.json()['tokens']['access_token']}"},
    )

    assert preview.json()["org_name"] == "Equipo"
    assert preview.json()["user_exists"] is False
    assert accepted.status_code == 200
    assert me.json()["memberships"][0]["role"] == "manager"


async def test_invitation_is_single_use(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    owner, _ = await make_member(session, org, Role.OWNER)
    token = await invite(client, headers_for(owner, org), "beto@empresa.local")
    body = {"name": "Beto", "password": "una-clave-larga"}

    await client.post(f"/api/v1/invitations/by-token/{token}/accept", json=body)
    again = await client.post(f"/api/v1/invitations/by-token/{token}/accept", json=body)

    assert again.status_code == 404


async def test_expired_invitation_is_rejected(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    owner, _ = await make_member(session, org, Role.OWNER)
    token = await invite(client, headers_for(owner, org), "beto@empresa.local")
    invitation = await session.scalar(select(Invitation))
    assert invitation is not None
    invitation.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    await session.flush()

    response = await client.get(f"/api/v1/invitations/by-token/{token}")

    assert response.status_code == 404


async def test_existing_user_accepts_while_signed_in(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    owner, _ = await make_member(session, org, Role.OWNER)
    other_org = await make_org(session, "Otra")
    beto, _ = await make_member(session, other_org, email="beto@empresa.local")
    token = await invite(client, headers_for(owner, org), "beto@empresa.local")

    anonymous = await client.post(
        f"/api/v1/invitations/by-token/{token}/accept",
        json={"name": "Beto", "password": PASSWORD},
    )
    accepted = await client.post(
        f"/api/v1/invitations/by-token/{token}/accept",
        headers=headers_for(beto, other_org),
        json={},
    )

    assert anonymous.status_code == 401
    assert accepted.status_code == 200
    assert accepted.json()["tokens"] is None
    joined = await session.scalar(
        select(Membership).where(Membership.user_id == beto.id, Membership.org_id == org.id)
    )
    assert joined is not None


async def test_signed_in_user_with_other_email_is_refused(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    owner, _ = await make_member(session, org, Role.OWNER)
    other_org = await make_org(session, "Otra")
    carla, _ = await make_member(session, other_org, email="carla@empresa.local")
    token = await invite(client, headers_for(owner, org), "beto@empresa.local")

    response = await client.post(
        f"/api/v1/invitations/by-token/{token}/accept",
        headers=headers_for(carla, other_org),
        json={},
    )

    assert response.status_code == 403


async def test_reinviting_replaces_pending_invitation(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    owner, _ = await make_member(session, org, Role.OWNER)
    first = await invite(client, headers_for(owner, org), "beto@empresa.local")
    await invite(client, headers_for(owner, org), "beto@empresa.local")

    old = await client.get(f"/api/v1/invitations/by-token/{first}")
    pending = await client.get("/api/v1/invitations", headers=headers_for(owner, org))

    assert old.status_code == 404
    assert len(pending.json()) == 1


async def test_cannot_invite_existing_member(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    owner, _ = await make_member(session, org, Role.OWNER, email="ana@empresa.local")

    response = await client.post(
        "/api/v1/invitations",
        headers=headers_for(owner, org),
        json={"email": "ANA@empresa.local"},
    )

    assert response.status_code == 409


async def test_invitations_of_other_org_cannot_be_revoked(
    client: AsyncClient, session: AsyncSession, org: Organization
) -> None:
    owner, _ = await make_member(session, org, Role.OWNER)
    other_org = await make_org(session, "Otra")
    intruder, _ = await make_member(session, other_org, Role.OWNER)
    await invite(client, headers_for(owner, org), "beto@empresa.local")
    invitation = await session.scalar(select(Invitation))
    assert invitation is not None

    response = await client.delete(
        f"/api/v1/invitations/{invitation.id}", headers=headers_for(intruder, other_org)
    )

    assert response.status_code == 404
    assert await session.scalar(select(User).where(User.email == "beto@empresa.local")) is None
