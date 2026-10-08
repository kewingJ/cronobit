from httpx import AsyncClient

from app import __version__


async def test_health_returns_name_version_and_mode(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"name": "cronobit", "version": __version__, "mode": "local"}


async def test_health_echoes_request_id(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"X-Request-ID": "abc123"})

    assert response.headers["x-request-id"] == "abc123"


async def test_health_generates_request_id_when_missing(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert len(response.headers["x-request-id"]) == 32
