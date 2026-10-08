from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job, JobStatus, Membership, Organization, Role, TimeEntry, User


async def make_user(session: AsyncSession, email: str = "ana@example.com") -> User:
    user = User(email=email, name="Ana", password_hash="x")
    session.add(user)
    await session.flush()
    return user


async def test_user_defaults_and_uuid7_id(session: AsyncSession) -> None:
    user = await make_user(session)
    await session.refresh(user)

    assert user.id.version == 7
    assert (user.timezone, user.locale, user.theme) == ("UTC", "es", "system")
    assert user.created_at.tzinfo is not None


async def test_email_is_case_insensitive_unique(session: AsyncSession) -> None:
    await make_user(session, "Ana@Example.com")

    found = await session.scalar(select(User).where(User.email == "ana@example.com"))
    assert found is not None

    with pytest.raises(IntegrityError):
        await make_user(session, "ANA@example.com")


async def test_membership_unique_per_org_and_user(session: AsyncSession) -> None:
    user = await make_user(session)
    org = Organization(name="Equipo", slug="equipo")
    session.add(org)
    await session.flush()
    session.add(Membership(org_id=org.id, user_id=user.id, role=Role.OWNER))
    await session.flush()

    session.add(Membership(org_id=org.id, user_id=user.id, role=Role.MEMBER))
    with pytest.raises(IntegrityError):
        await session.flush()


def test_role_ranking() -> None:
    membership = Membership(role=Role.MANAGER)

    assert membership.has_role(Role.MEMBER)
    assert membership.has_role(Role.MANAGER)
    assert not membership.has_role(Role.ADMIN)


async def test_job_defaults(session: AsyncSession) -> None:
    job = Job(type="cleanup_tokens")
    session.add(job)
    await session.flush()
    await session.refresh(job)

    assert job.status == JobStatus.QUEUED
    assert (job.attempts, job.max_attempts) == (0, 5)
    assert job.payload == {}


async def test_database_allows_one_running_timer_per_user(session: AsyncSession) -> None:
    user = await make_user(session, "timer@example.com")
    org = Organization(name="T", slug="t-timer")
    session.add(org)
    await session.flush()
    started = datetime(2026, 10, 6, 15, 0, tzinfo=UTC)
    session.add(TimeEntry(org_id=org.id, user_id=user.id, started_at=started))
    await session.flush()

    session.add(TimeEntry(org_id=org.id, user_id=user.id, started_at=started))
    with pytest.raises(IntegrityError):
        await session.flush()
