import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.web_session import REFRESH_COOKIE
from tests.factories import PASSWORD, make_member, make_org

EMAIL = "ana@empresa.local"


@pytest.fixture
async def ana(session: AsyncSession) -> None:
    org = await make_org(session)
    await make_member(session, org, email=EMAIL)


async def login(client: AsyncClient) -> tuple[dict, str]:
    response = await client.post(
        "/api/v1/auth/web/login", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return response.json(), response.headers["set-cookie"]


async def test_login_puts_refresh_token_in_httponly_cookie(client: AsyncClient, ana: None) -> None:
    body, cookie = await login(client)

    assert "refresh_token" not in body
    assert body["access_token"]
    assert f"{REFRESH_COOKIE}=" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie
    assert "Path=/api/v1/auth/web" in cookie
    assert "Secure" not in cookie  # http (LAN) must keep working


async def test_secure_cookie_when_served_over_https(
    client: AsyncClient, settings: Settings, ana: None
) -> None:
    settings.public_url = "https://cronobit.example.com"

    _, cookie = await login(client)

    assert "Secure" in cookie


async def test_refresh_rotates_the_cookie(client: AsyncClient, ana: None) -> None:
    await login(client)
    old = client.cookies.get(REFRESH_COOKIE)

    refreshed = await client.post("/api/v1/auth/web/refresh")
    new = client.cookies.get(REFRESH_COOKIE)

    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]
    assert old and new and old != new


async def test_refresh_without_cookie_is_unauthorized(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/web/refresh")

    assert response.status_code == 401


async def test_logout_clears_the_cookie_and_revokes(client: AsyncClient, ana: None) -> None:
    await login(client)
    old = client.cookies.get(REFRESH_COOKIE)

    logout = await client.post("/api/v1/auth/web/logout")
    client.cookies.set(REFRESH_COOKIE, old or "", path="/api/v1/auth/web")
    reuse = await client.post("/api/v1/auth/web/refresh")

    assert logout.status_code == 204
    assert (
        "Max-Age=0" in logout.headers["set-cookie"]
        or "expires" in logout.headers["set-cookie"].lower()
    )
    assert reuse.status_code == 401
