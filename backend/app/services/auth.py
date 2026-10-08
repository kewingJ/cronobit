import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, exists, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import Conflict, TooManyRequests, Unauthorized
from app.core.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    password_needs_rehash,
    verify_password,
)
from app.db.ids import new_id
from app.models import LoginAttempt, Membership, Organization, RefreshToken, Role, User
from app.schemas.auth import BootstrapIn


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int


def slugify(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")
    return slug[:80] or "org"


async def unique_org_slug(session: AsyncSession, name: str) -> str:
    base = slugify(name)
    slug, suffix = base, 2
    while await session.scalar(select(exists().where(Organization.slug == slug))):
        slug, suffix = f"{base}-{suffix}", suffix + 1
    return slug


async def default_org_id(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID | None:
    return await session.scalar(
        select(Membership.org_id)
        .where(Membership.user_id == user_id, Membership.active.is_(True))
        .order_by(Membership.created_at)
        .limit(1)
    )


async def issue_tokens(
    session: AsyncSession,
    settings: Settings,
    user_id: uuid.UUID,
    *,
    family_id: uuid.UUID | None = None,
) -> IssuedTokens:
    """Creates a refresh token (new family unless rotating) and a matching access token."""
    raw, token_hash = new_refresh_token()
    session.add(
        RefreshToken(
            user_id=user_id,
            family_id=family_id or new_id(),
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
        )
    )
    ttl = timedelta(minutes=settings.access_token_minutes)
    access = create_access_token(
        user_id, await default_org_id(session, user_id), secret=settings.jwt_secret, ttl=ttl
    )
    return IssuedTokens(access, raw, int(ttl.total_seconds()))


async def bootstrap(session: AsyncSession, settings: Settings, data: BootstrapIn) -> IssuedTokens:
    """Creates the first owner and organization. Only allowed while there are no users."""
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtext('cronobit_bootstrap'))"))
    if await session.scalar(select(exists().select_from(User))):
        raise Conflict("The server already has users")

    user = User(
        email=data.email,
        name=data.name,
        password_hash=hash_password(data.password),
        timezone=settings.tz_default,
    )
    org = Organization(name=data.org_name, slug=await unique_org_slug(session, data.org_name))
    session.add_all([user, org])
    await session.flush()
    session.add(Membership(org_id=org.id, user_id=user.id, role=Role.OWNER))
    await session.flush()

    tokens = await issue_tokens(session, settings, user.id)
    await session.commit()
    return tokens


async def login(
    session: AsyncSession, settings: Settings, email: str, password: str, client_ip: str
) -> IssuedTokens:
    key = f"{client_ip}|{email.lower()}"
    window_start = datetime.now(UTC) - timedelta(seconds=settings.login_window_seconds)
    recent_failures = await session.scalar(
        select(func.count())
        .select_from(LoginAttempt)
        .where(LoginAttempt.key == key, LoginAttempt.attempted_at > window_start)
    )
    if (recent_failures or 0) >= settings.login_max_attempts:
        raise TooManyRequests(
            "Too many login attempts, try again later",
            details={"retry_after": settings.login_window_seconds},
        )

    user = await session.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(user.password_hash, password):
        session.add(LoginAttempt(key=key))
        await session.commit()
        raise Unauthorized("Invalid email or password")

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    await session.execute(delete(LoginAttempt).where(LoginAttempt.key == key))
    tokens = await issue_tokens(session, settings, user.id)
    await session.commit()
    return tokens


async def revoke_family(session: AsyncSession, family_id: uuid.UUID) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )


async def refresh(session: AsyncSession, settings: Settings, raw_token: str) -> IssuedTokens:
    """Rotates a refresh token. Reusing a revoked token revokes its whole family."""
    token = await session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw_token))
        .with_for_update()
    )
    if token is None:
        raise Unauthorized("Invalid refresh token")
    if token.revoked_at is not None:
        await revoke_family(session, token.family_id)
        await session.commit()
        raise Unauthorized("Refresh token reuse detected; please sign in again")
    if token.expires_at <= datetime.now(UTC):
        raise Unauthorized("Refresh token expired")

    token.revoked_at = datetime.now(UTC)
    tokens = await issue_tokens(session, settings, token.user_id, family_id=token.family_id)
    await session.commit()
    return tokens


async def logout(session: AsyncSession, raw_token: str) -> None:
    token = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
    )
    if token is not None:
        await revoke_family(session, token.family_id)
        await session.commit()
