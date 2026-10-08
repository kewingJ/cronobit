from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from app import __version__
from app.api.v1 import api_router
from app.core.config import INSECURE_JWT_SECRET, Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import RequestContextMiddleware, configure_logging, get_logger
from app.db.session import Database


def operation_id(route: APIRoute) -> str:
    """Readable, stable operation ids for the generated TS types (e.g. `auth_login`)."""
    prefix = str(route.tags[0]) if route.tags else "default"
    return f"{prefix}_{route.name}"


def create_app(settings: Settings | None = None, database: Database | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_json)
    db = database or Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # At startup, not in create_app: exporting the OpenAPI must print only the JSON.
        if settings.jwt_secret == INSECURE_JWT_SECRET:
            # Only possible in local mode (config refuses it elsewhere): sessions could be forged.
            get_logger("cronobit").warning(
                "insecure_jwt_secret", hint="Set a random JWT_SECRET (scripts/setup.sh does it)"
            )
        yield
        await db.dispose()

    app = FastAPI(
        title="Cronobit API",
        version=__version__,
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        redoc_url=None,
        lifespan=lifespan,
        generate_unique_id_function=operation_id,
    )
    app.state.db = db
    app.dependency_overrides[get_settings] = lambda: settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
