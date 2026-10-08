import re
import uuid
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.models import Role

# Deliberately permissive: self-hosted teams often use internal domains like `empresa.local`.
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+$")


def _check_email(value: str) -> str:
    value = value.strip()
    if not EMAIL_PATTERN.match(value):
        raise ValueError("Invalid email address")
    return value


def _check_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Unknown time zone") from exc
    return value


Email = Annotated[str, Field(max_length=320), AfterValidator(_check_email)]
Password = Annotated[str, Field(min_length=8, max_length=256)]


class BootstrapIn(BaseModel):
    email: Email
    password: Password
    name: Annotated[str, Field(min_length=1, max_length=200)]
    org_name: Annotated[str, Field(min_length=1, max_length=200)]


class LoginIn(BaseModel):
    email: Email
    password: Annotated[str, Field(min_length=1, max_length=256)]


class RefreshIn(BaseModel):
    refresh_token: Annotated[str, Field(min_length=1, max_length=256)]


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int


class WebSessionOut(BaseModel):
    """Like TokenOut, without the refresh token (it lives in an httpOnly cookie)."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int


class MembershipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    org_id: uuid.UUID
    org_name: str
    role: Role


class MeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    name: str
    timezone: str
    locale: str
    theme: str
    jira_auto_in_progress: bool = False
    memberships: list[MembershipOut]


class MePatch(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    timezone: Annotated[str, Field(max_length=64), AfterValidator(_check_timezone)] | None = None
    locale: Literal["es", "en"] | None = None
    theme: Literal["system", "light", "dark"] | None = None
    jira_auto_in_progress: bool | None = None
