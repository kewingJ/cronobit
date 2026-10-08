from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.models import Job, JobStatus, LoginAttempt, RefreshToken, User
from app.services.jobs import enqueue
from app.worker.jobs.cleanup_tokens import cleanup_tokens
from app.worker.registry import JobHandler
from app.worker.runner import backoff_delay, claim_jobs, process_batch, requeue_stale_jobs


def factory_for(session: AsyncSession) -> Any:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncSession]:
        yield session

    return factory


async def ok_handler(session: AsyncSession, payload: dict[str, Any], _job: Job) -> None:
    session.add(LoginAttempt(key=payload["key"]))


async def failing_handler(_: AsyncSession, __: dict[str, Any], ___: Job) -> None:
    raise RuntimeError("Jira is down")


HANDLERS: dict[str, JobHandler] = {"ok": ok_handler, "fail": failing_handler}


async def test_successful_job_is_marked_done(session: AsyncSession) -> None:
    job = await enqueue(session, "ok", {"key": "from-job"})

    processed = await process_batch(factory_for(session), HANDLERS)

    await session.refresh(job)
    assert processed == 1
    assert job.status == JobStatus.DONE
    assert job.attempts == 1
    assert await session.scalar(select(LoginAttempt).where(LoginAttempt.key == "from-job"))


async def test_failing_job_is_retried_with_backoff(session: AsyncSession) -> None:
    job = await enqueue(session, "fail", max_attempts=3)

    await process_batch(factory_for(session), HANDLERS)

    await session.refresh(job)
    assert job.status == JobStatus.QUEUED
    assert job.attempts == 1
    assert job.last_error == "RuntimeError: Jira is down"
    assert job.run_after > datetime.now(UTC)


async def test_job_fails_after_max_attempts(session: AsyncSession) -> None:
    job = await enqueue(session, "fail", max_attempts=2)
    for _ in range(2):
        job.run_after = datetime.now(UTC) - timedelta(seconds=1)
        await session.flush()
        await process_batch(factory_for(session), HANDLERS)
        await session.refresh(job)

    assert job.status == JobStatus.FAILED
    assert job.attempts == 2


async def test_unknown_job_type_fails_cleanly(session: AsyncSession) -> None:
    job = await enqueue(session, "does_not_exist", max_attempts=1)

    await process_batch(factory_for(session), HANDLERS)

    await session.refresh(job)
    assert job.status == JobStatus.FAILED
    assert "No handler registered" in (job.last_error or "")


async def test_future_jobs_are_not_claimed(session: AsyncSession) -> None:
    await enqueue(session, "ok", {"key": "later"}, run_after=datetime.now(UTC) + timedelta(hours=1))

    assert await process_batch(factory_for(session), HANDLERS) == 0


async def test_stale_running_jobs_are_requeued(session: AsyncSession) -> None:
    job = await enqueue(session, "ok", {"key": "stale"})
    job.status = JobStatus.RUNNING
    job.locked_at = datetime.now(UTC) - timedelta(hours=1)
    await session.flush()

    await requeue_stale_jobs(session)

    await session.refresh(job)
    assert job.status == JobStatus.QUEUED


async def test_concurrent_workers_never_claim_the_same_job(engine: AsyncEngine) -> None:
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as setup:
        ids = {(await enqueue(setup, "ok", {"key": f"c{i}"})).id for i in range(4)}
        await setup.commit()
    try:
        async with maker() as first, maker() as second:
            # The first worker holds its row locks while the second one claims.
            claimed_first = (
                await first.scalars(
                    select(Job.id).where(Job.id.in_(ids)).limit(2).with_for_update(skip_locked=True)
                )
            ).all()
            claimed_second = await claim_jobs(second, limit=10)
            await first.rollback()

        assert len(claimed_first) == 2
        assert set(claimed_first).isdisjoint(claimed_second)
        assert set(claimed_second) == ids - set(claimed_first)
    finally:
        async with maker() as cleanup:
            await cleanup.execute(delete(Job).where(Job.id.in_(ids)))
            await cleanup.commit()


async def test_cleanup_tokens_removes_expired_data(session: AsyncSession) -> None:
    user = User(email="t@example.com", name="T", password_hash="x")
    session.add(user)
    await session.flush()
    now = datetime.now(UTC)
    expired = RefreshToken(
        user_id=user.id, family_id=user.id, token_hash="a" * 64, expires_at=now - timedelta(1)
    )
    old_revoked = RefreshToken(
        user_id=user.id,
        family_id=user.id,
        token_hash="b" * 64,
        expires_at=now + timedelta(days=10),
        revoked_at=now - timedelta(days=8),
    )
    valid = RefreshToken(
        user_id=user.id, family_id=user.id, token_hash="c" * 64, expires_at=now + timedelta(1)
    )
    session.add_all([expired, old_revoked, valid])
    session.add(LoginAttempt(key="old", attempted_at=now - timedelta(days=2)))
    await session.flush()

    await cleanup_tokens(session, {})

    remaining = (await session.scalars(select(RefreshToken.token_hash))).all()
    assert remaining == ["c" * 64]
    assert await session.scalar(select(LoginAttempt).where(LoginAttempt.key == "old")) is None


def test_backoff_grows_and_is_capped() -> None:
    assert timedelta(seconds=15) <= backoff_delay(1) <= timedelta(seconds=30)
    assert timedelta(seconds=60) <= backoff_delay(3) <= timedelta(seconds=120)
    assert backoff_delay(30) <= timedelta(hours=1)
