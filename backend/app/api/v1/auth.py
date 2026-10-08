from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from app.core.config import Settings
from app.core.deps import SessionDep, SettingsDep
from app.core.errors import NotFound, Unauthorized
from app.core.web_session import REFRESH_COOKIE, clear_refresh_cookie, set_refresh_cookie
from app.schemas.auth import BootstrapIn, LoginIn, RefreshIn, TokenOut, WebSessionOut
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def token_out(tokens: auth_service.IssuedTokens) -> TokenOut:
    return TokenOut(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=tokens.expires_in,
    )


@router.post("/bootstrap", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
async def bootstrap(data: BootstrapIn, session: SessionDep, settings: SettingsDep) -> TokenOut:
    """Creates the first administrator and organization. Fails once any user exists.

    Disabled unless BOOTSTRAP_API=true (tests, CI); installations use scripts.create_admin.
    """
    if not settings.bootstrap_api:
        raise NotFound("Not found")
    return token_out(await auth_service.bootstrap(session, settings, data))


@router.post("/login", response_model=TokenOut)
async def login(
    data: LoginIn, request: Request, session: SessionDep, settings: SettingsDep
) -> TokenOut:
    client_ip = request.client.host if request.client else "unknown"
    tokens = await auth_service.login(session, settings, data.email, data.password, client_ip)
    return token_out(tokens)


@router.post("/refresh", response_model=TokenOut)
async def refresh(data: RefreshIn, session: SessionDep, settings: SettingsDep) -> TokenOut:
    return token_out(await auth_service.refresh(session, settings, data.refresh_token))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshIn, session: SessionDep) -> None:
    await auth_service.logout(session, data.refresh_token)


# Web app: same flows, refresh token in an httpOnly cookie instead of the JSON body.

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def web_session(
    response: Response, settings: Settings, tokens: auth_service.IssuedTokens
) -> WebSessionOut:
    set_refresh_cookie(response, settings, tokens.refresh_token)
    return WebSessionOut(access_token=tokens.access_token, expires_in=tokens.expires_in)


@router.post("/web/login", response_model=WebSessionOut)
async def web_login(
    data: LoginIn,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
) -> WebSessionOut:
    client_ip = request.client.host if request.client else "unknown"
    tokens = await auth_service.login(session, settings, data.email, data.password, client_ip)
    return web_session(response, settings, tokens)


@router.post("/web/refresh", response_model=WebSessionOut)
async def web_refresh(
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    refresh_token: RefreshCookie = None,
) -> WebSessionOut:
    if not refresh_token:
        raise Unauthorized("No session")
    try:
        tokens = await auth_service.refresh(session, settings, refresh_token)
    except Unauthorized:
        clear_refresh_cookie(response, settings)
        raise
    return web_session(response, settings, tokens)


@router.post("/web/logout", status_code=status.HTTP_204_NO_CONTENT)
async def web_logout(
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    refresh_token: RefreshCookie = None,
) -> None:
    if refresh_token:
        await auth_service.logout(session, refresh_token)
    clear_refresh_cookie(response, settings)
