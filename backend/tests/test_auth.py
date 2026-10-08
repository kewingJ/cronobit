import uuid
from datetime import timedelta

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import CurrentMembership
from app.core.security import create_access_token
from app.models import Membership, Organization, RefreshToken, Role, User
from app.services.auth import unique_org_slug
from tests.factories import TEST_SECRET

ADMIN = {
    "email": "ana@example.com",
    "password": "correct-horse-battery",
    "name": "Ana",
    "org_name": "Equipo Ágil",
}


async def bootstrap(client: AsyncClient) -> dict[str, str]:
    response = await client.post("/api/v1/auth/bootstrap", json=ADMIN)
    assert response.status_code == 201, response.text
    tokens: dict[str, str] = response.json()
    return tokens


async def login(client: AsyncClient, password: str = ADMIN["password"]) -> Response:
    return await client.post(
        "/api/v1/auth/login", json={"email": ADMIN["email"], "password": password}
    )


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_bootstrap_creates_owner_and_org(client: AsyncClient, session: AsyncSession) -> None:
    tokens = await bootstrap(client)

    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 900
    membership = await session.scalar(select(Membership))
    org = await session.scalar(select(Organization))
    assert membership is not None and membership.role == Role.OWNER
    assert org is not None and org.slug == "equipo-agil"


async def test_bootstrap_only_once(client: AsyncClient) -> None:
    await bootstrap(client)

    response = await client.post("/api/v1/auth/bootstrap", json={**ADMIN, "email": "b@x.io"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


async def test_bootstrap_rejects_short_password(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/bootstrap", json={**ADMIN, "password": "short"})

    assert response.status_code == 422


async def test_bootstrap_accepts_internal_domains(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/bootstrap", json={**ADMIN, "email": "admin@cronobit.local"}
    )

    assert response.status_code == 201


async def test_login_is_case_insensitive_on_email(client: AsyncClient) -> None:
    await bootstrap(client)

    response = await client.post(
        "/api/v1/auth/login", json={"email": "ANA@example.com", "password": ADMIN["password"]}
    )

    assert response.status_code == 200
    assert response.json()["access_token"]


@pytest.mark.parametrize(
    ("email", "password"),
    [(ADMIN["email"], "wrong-password"), ("nobody@example.com", ADMIN["password"])],
)
async def test_login_failure_is_generic(client: AsyncClient, email: str, password: str) -> None:
    await bootstrap(client)

    response = await client.post("/api/v1/auth/login", json={"email": email, "password": password})

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid email or password"


async def test_login_rate_limited_after_five_failures(client: AsyncClient) -> None:
    await bootstrap(client)
    for _ in range(5):
        assert (await login(client, "wrong-password")).status_code == 401

    response = await login(client)

    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"


async def test_successful_login_resets_failure_count(client: AsyncClient) -> None:
    await bootstrap(client)
    for _ in range(4):
        await login(client, "wrong-password")
    assert (await login(client)).status_code == 200

    for _ in range(4):
        await login(client, "wrong-password")

    assert (await login(client)).status_code == 200


async def test_refresh_rotates_token(client: AsyncClient) -> None:
    tokens = await bootstrap(client)

    response = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )

    assert response.status_code == 200
    rotated = response.json()
    assert rotated["refresh_token"] != tokens["refresh_token"]
    me = await client.get("/api/v1/me", headers=auth(rotated["access_token"]))
    assert me.status_code == 200


async def test_refresh_reuse_revokes_family(client: AsyncClient, session: AsyncSession) -> None:
    tokens = await bootstrap(client)
    first = tokens["refresh_token"]
    rotated = (await client.post("/api/v1/auth/refresh", json={"refresh_token": first})).json()

    reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": first})
    after = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": rotated["refresh_token"]}
    )

    assert reuse.status_code == 401
    assert after.status_code == 401
    active = await session.scalar(
        select(func.count()).select_from(RefreshToken).where(RefreshToken.revoked_at.is_(None))
    )
    assert active == 0


async def test_refresh_with_unknown_token(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/refresh", json={"refresh_token": "nope"})

    assert response.status_code == 401


async def test_logout_revokes_refresh_token(client: AsyncClient) -> None:
    tokens = await bootstrap(client)

    logout = await client.post(
        "/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}
    )
    response = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )

    assert logout.status_code == 204
    assert response.status_code == 401


async def test_me_requires_token(client: AsyncClient) -> None:
    response = await client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_me_rejects_expired_token(client: AsyncClient, session: AsyncSession) -> None:
    await bootstrap(client)
    user = await session.scalar(select(User))
    assert user is not None
    token = create_access_token(user.id, None, secret=TEST_SECRET, ttl=timedelta(seconds=-1))

    response = await client.get("/api/v1/me", headers=auth(token))

    assert response.status_code == 401


async def test_me_returns_profile_and_memberships(client: AsyncClient) -> None:
    tokens = await bootstrap(client)

    response = await client.get("/api/v1/me", headers=auth(tokens["access_token"]))

    body = response.json()
    assert body["email"] == ADMIN["email"]
    assert body["locale"] == "es"
    assert body["timezone"] == "America/Managua"
    assert body["memberships"][0]["org_name"] == ADMIN["org_name"]
    assert body["memberships"][0]["role"] == "owner"


async def test_patch_me_updates_preferences(client: AsyncClient) -> None:
    tokens = await bootstrap(client)

    response = await client.patch(
        "/api/v1/me",
        headers=auth(tokens["access_token"]),
        json={"locale": "en", "theme": "dark", "timezone": "America/Managua"},
    )

    assert response.status_code == 200
    assert (response.json()["locale"], response.json()["theme"]) == ("en", "dark")


async def test_patch_me_rejects_unknown_timezone(client: AsyncClient) -> None:
    tokens = await bootstrap(client)

    response = await client.patch(
        "/api/v1/me", headers=auth(tokens["access_token"]), json={"timezone": "Mars/Base"}
    )

    assert response.status_code == 422


async def test_membership_of_another_org_is_not_found(
    app: FastAPI, client: AsyncClient, session: AsyncSession
) -> None:
    @app.get("/_test/org")
    async def org(membership: CurrentMembership) -> dict[str, str]:
        return {"org_id": str(membership.org_id)}

    tokens = await bootstrap(client)
    other = Organization(name="Otra", slug="otra")
    session.add(other)
    await session.flush()

    own = await client.get("/_test/org", headers=auth(tokens["access_token"]))
    foreign = await client.get(
        "/_test/org", headers={**auth(tokens["access_token"]), "X-Org-Id": str(other.id)}
    )
    unknown = await client.get(
        "/_test/org", headers={**auth(tokens["access_token"]), "X-Org-Id": str(uuid.uuid4())}
    )

    assert own.status_code == 200
    assert foreign.status_code == 404
    assert unknown.status_code == 404


async def test_unique_org_slug_appends_suffix(session: AsyncSession) -> None:
    session.add(Organization(name="Equipo", slug="equipo"))
    await session.flush()

    assert await unique_org_slug(session, "Equipo") == "equipo-2"


async def test_bootstrap_is_off_unless_enabled(
    app: FastAPI, client: AsyncClient, settings: Settings
) -> None:
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(
        update={"bootstrap_api": False}
    )

    response = await client.post("/api/v1/auth/bootstrap", json=ADMIN)

    assert response.status_code == 404
