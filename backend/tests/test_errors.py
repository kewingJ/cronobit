from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import BaseModel

from app.core.errors import Conflict, NotFound, TooManyRequests


class Payload(BaseModel):
    name: str


def add_routes(app: FastAPI) -> None:
    @app.get("/_test/not-found")
    async def not_found() -> None:
        raise NotFound("Entry not found", details={"id": "x"})

    @app.get("/_test/conflict")
    async def conflict() -> None:
        raise Conflict("Already exists")

    @app.get("/_test/rate-limited")
    async def rate_limited() -> None:
        raise TooManyRequests("Slow down", details={"retry_after": 30})

    @app.post("/_test/validate")
    async def validate(payload: Payload) -> Payload:
        return payload

    @app.get("/_test/crash")
    async def crash() -> None:
        raise RuntimeError("boom")


async def test_domain_error_uses_uniform_format(app: FastAPI, client: AsyncClient) -> None:
    add_routes(app)

    response = await client.get("/_test/not-found")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "not_found", "message": "Entry not found", "details": {"id": "x"}}
    }


async def test_conflict_maps_to_409(app: FastAPI, client: AsyncClient) -> None:
    add_routes(app)

    response = await client.get("/_test/conflict")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


async def test_rate_limit_sets_retry_after(app: FastAPI, client: AsyncClient) -> None:
    add_routes(app)

    response = await client.get("/_test/rate-limited")

    assert response.status_code == 429
    assert response.headers["retry-after"] == "30"


async def test_validation_error_uses_uniform_format(app: FastAPI, client: AsyncClient) -> None:
    add_routes(app)

    response = await client.post("/_test/validate", json={})

    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_failed"
    assert body["details"]["errors"][0]["loc"] == ["body", "name"]


async def test_unknown_route_returns_not_found(client: AsyncClient) -> None:
    response = await client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_unhandled_error_hides_details(app: FastAPI, client: AsyncClient) -> None:
    add_routes(app)

    response = await client.get("/_test/crash")

    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "internal_error", "message": "Internal server error", "details": {}}
    }
