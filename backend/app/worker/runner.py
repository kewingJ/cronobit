"""Job worker: `python -m app.worker.runner`.

Claims queued jobs with `SELECT … FOR UPDATE SKIP LOCKED`, so several workers can run safely.
"""

import asyncio
import contextlib
import random
import signal
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import Database
from app.models import Job, JobStatus
from app.services.jobs import enqueue
from app.worker.errors import RetryLater
from app.worker.registry import HANDLERS, JobHandler

SessionFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]

BATCH_SIZE = 10
POLL_INTERVAL_SECONDS = 2.0
STALE_AFTER = timedelta(minutes=10)
CLEANUP_EVERY = timedelta(hours=1)
BACKOFF_BASE_SECONDS = 30
BACKOFF_MAX_SECONDS = 3600

logger = get_logger("cronobit.worker")


def backoff_delay(attempts: int) -> timedelta:
    """Exponential backoff with full jitter: 30 s, 60 s, 120 s… capped at 1 h."""
    ceiling = min(BACKOFF_MAX_SECONDS, BACKOFF_BASE_SECONDS * 2 ** max(attempts - 1, 0))
    return timedelta(seconds=random.uniform(ceiling / 2, ceiling))  # noqa: S311


async def claim_jobs(session: AsyncSession, limit: int = BATCH_SIZE) -> list[uuid.UUID]:
    now = datetime.now(UTC)
    jobs = (
        await session.scalars(
            select(Job)
            .where(Job.status == JobStatus.QUEUED, Job.run_after <= now)
            .order_by(Job.run_after)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    ).all()
    for job in jobs:
        job.status = JobStatus.RUNNING
        job.locked_at = now
        job.attempts += 1
    await session.commit()
    return [job.id for job in jobs]


async def requeue_stale_jobs(session: AsyncSession) -> None:
    """Jobs left `running` by a crashed worker go back to the queue."""
    await session.execute(
        update(Job)
        .where(Job.status == JobStatus.RUNNING, Job.locked_at < datetime.now(UTC) - STALE_AFTER)
        .values(status=JobStatus.QUEUED, locked_at=None)
    )
    await session.commit()


async def run_job(
    session_factory: SessionFactory,
    job_id: uuid.UUID,
    handlers: dict[str, JobHandler],
) -> None:
    async with session_factory() as session:
        job = await session.get(Job, job_id)
        if job is None:
            return
        log = logger.bind(job_id=str(job.id), job_type=job.type, attempt=job.attempts)
        handler = handlers.get(job.type)
        try:
            if handler is None:
                raise LookupError(f"No handler registered for job type {job.type!r}")
            await handler(session, job.payload, job)
        except RetryLater as exc:
            await session.rollback()
            job = await session.get(Job, job_id, populate_existing=True)
            if job is None:
                return
            job.status = JobStatus.QUEUED
            job.locked_at = None
            job.last_error = str(exc)
            job.run_after = datetime.now(UTC) + exc.delay
            # A requested wait (rate limit) does not consume an attempt.
            job.attempts = max(0, job.attempts - 1)
            log.info("job_retry_later", delay_s=exc.delay.total_seconds())
        except Exception as exc:
            await session.rollback()
            job = await session.get(Job, job_id, populate_existing=True)
            if job is None:
                return
            job.last_error = f"{type(exc).__name__}: {exc}"[:2000]
            job.locked_at = None
            if job.attempts >= job.max_attempts:
                job.status = JobStatus.FAILED
                log.error("job_failed", error=job.last_error)
            else:
                job.status = JobStatus.QUEUED
                job.run_after = datetime.now(UTC) + backoff_delay(job.attempts)
                log.warning("job_retry", error=job.last_error, run_after=job.run_after.isoformat())
        else:
            job.status = JobStatus.DONE
            job.locked_at = None
            job.last_error = None
            log.info("job_done")
        await session.commit()


async def process_batch(
    session_factory: SessionFactory, handlers: dict[str, JobHandler] = HANDLERS
) -> int:
    async with session_factory() as session:
        job_ids = await claim_jobs(session)
    for job_id in job_ids:
        await run_job(session_factory, job_id, handlers)
    return len(job_ids)


async def run_forever(database: Database, stop: asyncio.Event) -> None:
    next_cleanup = datetime.now(UTC)
    logger.info("worker_started")
    while not stop.is_set():
        try:
            async with database.sessionmaker() as session:
                await requeue_stale_jobs(session)
                if datetime.now(UTC) >= next_cleanup:
                    await enqueue(session, "cleanup_tokens", max_attempts=1)
                    await session.commit()
                    next_cleanup = datetime.now(UTC) + CLEANUP_EVERY
            processed = await process_batch(database.sessionmaker)
        except Exception:
            logger.exception("worker_loop_error")
            processed = 0
        if processed == 0:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=POLL_INTERVAL_SECONDS)
    logger.info("worker_stopped")


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    database = Database(settings.database_url)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    try:
        await run_forever(database, stop)
    finally:
        await database.dispose()


if __name__ == "__main__":
    asyncio.run(main())
