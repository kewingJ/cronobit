import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import NotFound, Unauthorized
from app.core.security import decode_access_token
from app.db.session import get_session
from app.models import Membership, User

SessionDep = Annotated[AsyncSession, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    user: User
    token_org_id: uuid.UUID | None


async def current_principal(
    session: SessionDep,
    settings: SettingsDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> Principal:
    if credentials is None:
        raise Unauthorized("Missing access token")
    claims = decode_access_token(credentials.credentials, secret=settings.jwt_secret)
    user = await session.get(User, claims.user_id)
    if user is None:
        raise Unauthorized("Invalid or expired access token")
    return Principal(user=user, token_org_id=claims.org_id)


PrincipalDep = Annotated[Principal, Depends(current_principal)]


async def current_user(principal: PrincipalDep) -> User:
    return principal.user


CurrentUser = Annotated[User, Depends(current_user)]


async def current_membership(
    session: SessionDep,
    principal: PrincipalDep,
    x_org_id: Annotated[uuid.UUID | None, Header()] = None,
) -> Membership:
    """Active membership for the org in `X-Org-Id`, or the org stored in the access token."""
    org_id = x_org_id or principal.token_org_id
    if org_id is None:
        raise NotFound("Organization not found")
    membership = await session.scalar(
        select(Membership).where(
            Membership.user_id == principal.user.id,
            Membership.org_id == org_id,
            Membership.active.is_(True),
        )
    )
    if membership is None:
        raise NotFound("Organization not found")
    return membership


CurrentMembership = Annotated[Membership, Depends(current_membership)]


async def optional_user(
    session: SessionDep,
    settings: SettingsDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User | None:
    """The signed-in user when a valid token is sent, otherwise None (public endpoints)."""
    if credentials is None:
        return None
    principal = await current_principal(session, settings, credentials)
    return principal.user


OptionalUser = Annotated[User | None, Depends(optional_user)]
