"""Web app session: the refresh token travels in an httpOnly cookie (ADR 0005/0006).

`Secure` is set only when PUBLIC_URL is https: local, LAN and Tailscale installs are served
over plain http, where browsers drop Secure cookies.
"""

from fastapi import Response

from app.core.config import Settings

REFRESH_COOKIE = "cronobit_refresh"
COOKIE_PATH = "/api/v1/auth/web"


def set_refresh_cookie(response: Response, settings: Settings, refresh_token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=settings.refresh_token_days * 24 * 3600,
        path=COOKIE_PATH,
        httponly=True,
        samesite="strict",
        secure=settings.public_url.lower().startswith("https://"),
    )


def clear_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        REFRESH_COOKIE,
        path=COOKIE_PATH,
        httponly=True,
        samesite="strict",
        secure=settings.public_url.lower().startswith("https://"),
    )
