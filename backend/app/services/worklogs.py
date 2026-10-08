"""Sending tracked time to Jira as worklogs ("revisar y enviar").

Life of an entry linked to a Jira task:
  running → none · stopped/edited → pending · person sends → queued · job → synced | error,
  or skipped when shorter than 60 s (Jira rejects those). Editing a synced entry makes it
  pending again (the next send updates the same worklog); deleting it removes the worklog.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Integration,
    IntegrationProvider,
    IntegrationStatus,
    JiraSyncStatus,
    Membership,
    Task,
    TaskSource,
    TimeEntry,
    User,
)
from app.services.jobs import enqueue

MIN_WORKLOG_SECONDS = 60
SENDABLE = (JiraSyncStatus.PENDING, JiraSyncStatus.ERROR)


async def jira_task(session: AsyncSession, entry: TimeEntry) -> Task | None:
    if entry.task_id is None:
        return None
    task = await session.get(Task, entry.task_id)
    return task if task is not None and task.source == TaskSource.JIRA else None


async def active_integration(
    session: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID
) -> Integration | None:
    return await session.scalar(
        select(Integration).where(
            Integration.org_id == org_id,
            Integration.user_id == user_id,
            Integration.provider == IntegrationProvider.JIRA_CLOUD,
            Integration.status == IntegrationStatus.ACTIVE,
        )
    )


def duration_seconds(entry: TimeEntry) -> int:
    end = entry.ended_at or datetime.now(UTC)
    return int((end - entry.started_at).total_seconds())


async def _queue_worklog_removal(session: AsyncSession, entry: TimeEntry) -> None:
    if entry.jira_worklog_id and entry.jira_issue_key:
        await enqueue(
            session,
            "delete_worklog",
            {
                "entry_id": str(entry.id),
                "org_id": str(entry.org_id),
                "user_id": str(entry.user_id),
                "issue_key": entry.jira_issue_key,
                "worklog_id": entry.jira_worklog_id,
            },
        )


async def entry_changed(session: AsyncSession, entry: TimeEntry, *, deleted: bool = False) -> None:
    """Keeps the Jira status in step with the entry. Call after any meaningful change."""
    if deleted:
        await _queue_worklog_removal(session, entry)
        return
    task = await jira_task(session, entry)
    if task is None:
        # No longer linked to an issue: an already sent worklog has to go.
        await _queue_worklog_removal(session, entry)
        entry.jira_sync_status = JiraSyncStatus.NONE
        return
    if entry.ended_at is None:
        entry.jira_sync_status = JiraSyncStatus.NONE  # sent once it is stopped
        return
    entry.jira_sync_status = JiraSyncStatus.PENDING
    entry.jira_last_error = None


async def entry_started(session: AsyncSession, membership: Membership, entry: TimeEntry) -> None:
    """Optional per person: move the Jira issue to "In progress" when its timer starts."""
    task = await jira_task(session, entry)
    if task is None or not task.external_key:
        return
    user = await session.get(User, membership.user_id)
    if user is not None and user.preferences.get("jira_auto_in_progress"):
        await enqueue(
            session,
            "start_jira_issue",
            {
                "org_id": str(membership.org_id),
                "user_id": str(membership.user_id),
                "issue_key": task.external_key,
            },
            max_attempts=3,
        )


async def queue_push(
    session: AsyncSession, membership: Membership, entry_ids: list[uuid.UUID]
) -> tuple[int, int]:
    """Queues the person's sendable entries. Returns (queued, skipped)."""
    entries = list(
        await session.scalars(
            select(TimeEntry)
            .where(
                TimeEntry.id.in_(entry_ids),
                TimeEntry.org_id == membership.org_id,
                TimeEntry.user_id == membership.user_id,
                TimeEntry.deleted_at.is_(None),
                TimeEntry.ended_at.is_not(None),
                TimeEntry.jira_sync_status.in_(SENDABLE),
            )
            .with_for_update()
        )
    )
    queued = skipped = 0
    for entry in entries:
        if await jira_task(session, entry) is None:
            continue
        if duration_seconds(entry) < MIN_WORKLOG_SECONDS:
            entry.jira_sync_status = JiraSyncStatus.SKIPPED
            entry.jira_last_error = None
            skipped += 1
            continue
        entry.jira_sync_status = JiraSyncStatus.QUEUED
        entry.jira_last_error = None
        await enqueue(session, "push_worklog", {"entry_id": str(entry.id)}, max_attempts=6)
        queued += 1
    return queued, skipped


async def pending_entries(
    session: AsyncSession, membership: Membership, start: datetime | None, end: datetime | None
) -> list[TimeEntry]:
    """The person's entries that still need attention (or are being sent), newest first."""
    start = start or datetime.now(UTC) - timedelta(days=30)
    stmt = select(TimeEntry).where(
        TimeEntry.org_id == membership.org_id,
        TimeEntry.user_id == membership.user_id,
        TimeEntry.deleted_at.is_(None),
        TimeEntry.ended_at.is_not(None),
        TimeEntry.started_at >= start,
        TimeEntry.jira_sync_status.in_(
            (
                JiraSyncStatus.PENDING,
                JiraSyncStatus.QUEUED,
                JiraSyncStatus.ERROR,
                JiraSyncStatus.SKIPPED,
            )
        ),
    )
    if end is not None:
        stmt = stmt.where(TimeEntry.started_at < end)
    return list(await session.scalars(stmt.order_by(TimeEntry.started_at.desc()).limit(500)))
