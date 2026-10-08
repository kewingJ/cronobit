"""Small helpers to create orgs, members and auth headers in tests."""

import uuid
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models import Membership, Organization, Role, User

TEST_SECRET = "test-secret-with-at-least-32-bytes!"
PASSWORD = "correct-horse-battery"


async def make_org(session: AsyncSession, name: str = "Equipo") -> Organization:
    org = Organization(name=name, slug=f"{name.lower()}-{uuid.uuid4().hex[:8]}")
    session.add(org)
    await session.flush()
    return org


async def make_member(
    session: AsyncSession,
    org: Organization,
    role: Role = Role.MEMBER,
    email: str | None = None,
    name: str = "Ana",
) -> tuple[User, Membership]:
    user = User(
        email=email or f"{uuid.uuid4().hex[:12]}@example.com",
        name=name,
        password_hash=hash_password(PASSWORD),
    )
    session.add(user)
    await session.flush()
    membership = Membership(org_id=org.id, user_id=user.id, role=role)
    session.add(membership)
    await session.flush()
    return user, membership


def headers_for(user: User, org: Organization) -> dict[str, str]:
    token = create_access_token(user.id, org.id, secret=TEST_SECRET, ttl=timedelta(minutes=15))
    return {"Authorization": f"Bearer {token}"}
