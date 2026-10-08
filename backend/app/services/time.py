"""Time entries. Internal `_functions` only flush; public ones commit (sync batches reuse the
internal ones inside savepoints and commit once)."""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.pagination import Page, paginate, split_page
from app.db.ids import new_id
from app.models import (
    EntrySource,
    Membership,
    Project,
    Role,
    Tag,
    Task,
    TimeEntry,
    time_entry_tags,
)
from app.schemas.time import (
    EntryCreate,
    EntryFields,
    EntryPatch,
    ProjectRef,
    StartIn,
    StopIn,
    TaskRef,
    TimeEntryOut,
)
from app.services import worklogs
from app.services.catalog import get_project, get_task


def utcnow() -> datetime:
    return datetime.now(UTC)


# Output -----------------------------------------------------------------------------------


async def _tag_map(
    session: AsyncSession, entry_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[uuid.UUID]]:
    tags: dict[uuid.UUID, list[uuid.UUID]] = {entry_id: [] for entry_id in entry_ids}
    if entry_ids:
        rows = await session.execute(
            select(time_entry_tags.c.time_entry_id, time_entry_tags.c.tag_id).where(
                time_entry_tags.c.time_entry_id.in_(entry_ids)
            )
        )
        for entry_id, tag_id in rows:
            tags[entry_id].append(tag_id)
    return tags


class Refs:
    """Task and project summaries for a batch of entries (two queries, not one per entry)."""

    def __init__(self) -> None:
        self.tasks: dict[uuid.UUID, TaskRef] = {}
        self.projects: dict[uuid.UUID, ProjectRef] = {}


async def _refs(session: AsyncSession, entries: list[TimeEntry]) -> Refs:
    refs = Refs()
    task_ids = {entry.task_id for entry in entries if entry.task_id}
    project_ids = {entry.project_id for entry in entries if entry.project_id}
    if task_ids:
        for task in await session.scalars(select(Task).where(Task.id.in_(task_ids))):
            refs.tasks[task.id] = TaskRef(
                id=task.id,
                title=task.title,
                key=task.external_key,
                url=task.external_url,
                status=task.status,
                status_category=(task.external_meta or {}).get("status_category"),
            )
    if project_ids:
        for project in await session.scalars(select(Project).where(Project.id.in_(project_ids))):
            refs.projects[project.id] = ProjectRef(
                id=project.id, name=project.name, color=project.color
            )
    return refs


def _out(entry: TimeEntry, tag_ids: list[uuid.UUID], refs: Refs, now: datetime) -> TimeEntryOut:
    end = entry.ended_at or now
    return TimeEntryOut(
        id=entry.id,
        user_id=entry.user_id,
        project_id=entry.project_id,
        task_id=entry.task_id,
        task=refs.tasks.get(entry.task_id) if entry.task_id else None,
        project=refs.projects.get(entry.project_id) if entry.project_id else None,
        description=entry.description,
        started_at=entry.started_at,
        ended_at=entry.ended_at,
        duration_seconds=max(0, int((end - entry.started_at).total_seconds())),
        billable=entry.billable,
        source=entry.source,
        tag_ids=sorted(tag_ids),
        jira_sync_status=entry.jira_sync_status,
        jira_last_error=entry.jira_last_error,
        client_updated_at=entry.client_updated_at,
        updated_at=entry.updated_at,
    )


async def entries_out(session: AsyncSession, entries: list[TimeEntry]) -> list[TimeEntryOut]:
    tags = await _tag_map(session, [entry.id for entry in entries])
    refs = await _refs(session, entries)
    now = utcnow()
    return [_out(entry, tags[entry.id], refs, now) for entry in entries]


async def to_out(session: AsyncSession, entry: TimeEntry) -> TimeEntryOut:
    await session.refresh(entry)
    tags = await _tag_map(session, [entry.id])
    return _out(entry, tags[entry.id], await _refs(session, [entry]), utcnow())


# Access and validation --------------------------------------------------------------------


def ensure_editable(entry: TimeEntry) -> None:
    """Hook for locked periods and approved timesheets (Phase 2)."""


async def _visible_entry(
    session: AsyncSession,
    membership: Membership,
    entry_id: uuid.UUID,
    *,
    write: bool,
) -> TimeEntry:
    """Own entries always; others need manager+ to read and admin+ to write. Else 404."""
    stmt = select(TimeEntry).where(
        TimeEntry.id == entry_id,
        TimeEntry.org_id == membership.org_id,
        TimeEntry.deleted_at.is_(None),
    )
    if write:
        stmt = stmt.with_for_update()
    entry = await session.scalar(stmt)
    if entry is None:
        raise NotFound("Time entry not found")
    if entry.user_id != membership.user_id:
        needed = Role.ADMIN if write else Role.MANAGER
        if not membership.has_role(needed):
            raise NotFound("Time entry not found")
    return entry


async def _resolve_refs(
    session: AsyncSession,
    org_id: uuid.UUID,
    project_id: uuid.UUID | None,
    task_id: uuid.UUID | None,
) -> uuid.UUID | None:
    """Validates project/task belong to the org; a task without project inherits the task's."""
    if task_id is not None:
        try:
            task = await get_task(session, org_id, task_id)
        except NotFound as exc:
            raise ValidationFailed("Task not found", details={"field": "task_id"}) from exc
        if project_id is None:
            project_id = task.project_id
    if project_id is not None:
        try:
            await get_project(session, org_id, project_id)
        except NotFound as exc:
            raise ValidationFailed("Project not found", details={"field": "project_id"}) from exc
    return project_id


async def _set_tags(
    session: AsyncSession, org_id: uuid.UUID, entry_id: uuid.UUID, tag_ids: list[uuid.UUID]
) -> None:
    unique_ids = list(dict.fromkeys(tag_ids))
    if unique_ids:
        found = set(
            await session.scalars(
                select(Tag.id).where(Tag.id.in_(unique_ids), Tag.org_id == org_id)
            )
        )
        if len(found) != len(unique_ids):
            raise ValidationFailed("Tag not found", details={"field": "tag_ids"})
    await session.execute(
        delete(time_entry_tags).where(time_entry_tags.c.time_entry_id == entry_id)
    )
    if unique_ids:
        await session.execute(
            insert(time_entry_tags),
            [{"time_entry_id": entry_id, "tag_id": tag_id} for tag_id in unique_ids],
        )


async def _existing_for_id(
    session: AsyncSession, membership: Membership, entry_id: uuid.UUID | None
) -> TimeEntry | None:
    """A retried create/start with the same client id returns the entry instead of failing."""
    if entry_id is None:
        return None
    existing = await session.get(TimeEntry, entry_id)
    if existing is None:
        return None
    if existing.user_id != membership.user_id or existing.org_id != membership.org_id:
        raise Conflict("That id is already in use")
    return existing


async def _new_entry(
    session: AsyncSession,
    membership: Membership,
    fields: EntryFields,
    *,
    entry_id: uuid.UUID | None,
    started_at: datetime,
    ended_at: datetime | None,
    source: EntrySource,
    client_updated_at: datetime,
) -> TimeEntry:
    project_id = await _resolve_refs(session, membership.org_id, fields.project_id, fields.task_id)
    entry = TimeEntry(
        id=entry_id or new_id(),
        org_id=membership.org_id,
        user_id=membership.user_id,
        project_id=project_id,
        task_id=fields.task_id,
        description=fields.description.strip(),
        started_at=started_at,
        ended_at=ended_at,
        billable=fields.billable,
        source=source,
        client_updated_at=client_updated_at,
    )
    session.add(entry)
    try:
        await session.flush()
    except IntegrityError as exc:
        raise Conflict("Another timer is already running") from exc
    await _set_tags(session, membership.org_id, entry.id, fields.tag_ids)
    return entry


async def _running(session: AsyncSession, membership: Membership) -> TimeEntry | None:
    return await session.scalar(
        select(TimeEntry)
        .where(
            TimeEntry.user_id == membership.user_id,
            TimeEntry.ended_at.is_(None),
            TimeEntry.deleted_at.is_(None),
        )
        .with_for_update()
    )


# Operations -------------------------------------------------------------------------------


async def _start(
    session: AsyncSession, membership: Membership, data: StartIn, now: datetime
) -> TimeEntry:
    existing = await _existing_for_id(session, membership, data.id)
    if existing is not None:
        return existing

    started_at = data.started_at or now
    client_ts = data.client_updated_at or now
    running = await _running(session, membership)
    ended_at: datetime | None = None
    if running is not None:
        if started_at > running.started_at:
            # Starting a new timer stops the current one at the same instant.
            ensure_editable(running)
            running.ended_at = started_at
            running.client_updated_at = client_ts
            await session.flush()
            await worklogs.entry_changed(session, running)
        else:
            # An older start arriving late (another device): it ran until the newer one began.
            ended_at = running.started_at
            if ended_at <= started_at:
                raise ValidationFailed("A timer cannot start at the same instant as another")
    entry = await _new_entry(
        session,
        membership,
        data,
        entry_id=data.id,
        started_at=started_at,
        ended_at=ended_at,
        source=data.source,
        client_updated_at=client_ts,
    )
    if entry.ended_at is None:
        await worklogs.entry_started(session, membership, entry)
    else:
        await worklogs.entry_changed(session, entry)
    return entry


async def _stop_entry(
    session: AsyncSession, entry: TimeEntry, data: StopIn, now: datetime
) -> TimeEntry:
    ensure_editable(entry)
    ended_at = data.ended_at or now
    if ended_at <= entry.started_at:
        raise ValidationFailed("ended_at must be after started_at")
    entry.ended_at = ended_at
    entry.client_updated_at = data.client_updated_at or now
    await session.flush()
    await worklogs.entry_changed(session, entry)
    return entry


async def _create(
    session: AsyncSession, membership: Membership, data: EntryCreate, now: datetime
) -> TimeEntry:
    existing = await _existing_for_id(session, membership, data.id)
    if existing is not None:
        return existing
    entry = await _new_entry(
        session,
        membership,
        data,
        entry_id=data.id,
        started_at=data.started_at,
        ended_at=data.ended_at,
        source=data.source,
        client_updated_at=data.client_updated_at or now,
    )
    await worklogs.entry_changed(session, entry)
    return entry


def is_stale(entry: TimeEntry, client_updated_at: datetime | None) -> bool:
    """Last-write-wins: a change made earlier (on the client clock) than the stored one loses."""
    return client_updated_at is not None and client_updated_at < entry.client_updated_at


async def _update(
    session: AsyncSession, membership: Membership, entry: TimeEntry, data: EntryPatch, now: datetime
) -> TimeEntry:
    ensure_editable(entry)
    changes = data.model_dump(exclude_unset=True, exclude={"client_updated_at", "tag_ids"})
    if "task_id" in changes or "project_id" in changes:
        changes["project_id"] = await _resolve_refs(
            session,
            membership.org_id,
            changes.get("project_id", entry.project_id),
            changes.get("task_id", entry.task_id),
        )
    started_at = changes.get("started_at", entry.started_at)
    ended_at = changes.get("ended_at", entry.ended_at)
    if ended_at is not None and ended_at <= started_at:
        raise ValidationFailed("ended_at must be after started_at")
    if "description" in changes and changes["description"] is not None:
        changes["description"] = changes["description"].strip()
    for field, value in changes.items():
        setattr(entry, field, value)
    entry.client_updated_at = data.client_updated_at or now
    try:
        await session.flush()
    except IntegrityError as exc:
        raise Conflict("Another timer is already running") from exc
    if data.tag_ids is not None:
        await _set_tags(session, membership.org_id, entry.id, data.tag_ids)
    if changes.keys() & JIRA_RELEVANT_FIELDS:
        await worklogs.entry_changed(session, entry)
    return entry


# Fields that change what a worklog says in Jira (tags and billable do not).
JIRA_RELEVANT_FIELDS = {"started_at", "ended_at", "description", "task_id"}


async def _delete(
    session: AsyncSession, entry: TimeEntry, client_updated_at: datetime | None, now: datetime
) -> None:
    ensure_editable(entry)
    entry.deleted_at = now
    entry.client_updated_at = client_updated_at or now
    await worklogs.entry_changed(session, entry, deleted=True)


# Public API (commit) ----------------------------------------------------------------------


async def start(session: AsyncSession, membership: Membership, data: StartIn) -> TimeEntryOut:
    entry = await _start(session, membership, data, utcnow())
    await session.commit()
    return await to_out(session, entry)


async def stop_current(session: AsyncSession, membership: Membership, data: StopIn) -> TimeEntryOut:
    running = await _running(session, membership)
    if running is None:
        raise NotFound("No timer is running")
    entry = await _stop_entry(session, running, data, utcnow())
    await session.commit()
    return await to_out(session, entry)


async def current(session: AsyncSession, membership: Membership) -> TimeEntryOut | None:
    running = await session.scalar(
        select(TimeEntry).where(
            TimeEntry.user_id == membership.user_id,
            TimeEntry.org_id == membership.org_id,
            TimeEntry.ended_at.is_(None),
            TimeEntry.deleted_at.is_(None),
        )
    )
    return None if running is None else await to_out(session, running)


async def create(session: AsyncSession, membership: Membership, data: EntryCreate) -> TimeEntryOut:
    entry = await _create(session, membership, data, utcnow())
    await session.commit()
    return await to_out(session, entry)


async def get(session: AsyncSession, membership: Membership, entry_id: uuid.UUID) -> TimeEntryOut:
    return await to_out(session, await _visible_entry(session, membership, entry_id, write=False))


async def update(
    session: AsyncSession, membership: Membership, entry_id: uuid.UUID, data: EntryPatch
) -> TimeEntryOut:
    entry = await _visible_entry(session, membership, entry_id, write=True)
    if not is_stale(entry, data.client_updated_at):
        await _update(session, membership, entry, data, utcnow())
        await session.commit()
    return await to_out(session, entry)


async def remove(session: AsyncSession, membership: Membership, entry_id: uuid.UUID) -> None:
    entry = await _visible_entry(session, membership, entry_id, write=True)
    await _delete(session, entry, None, utcnow())
    await session.commit()


# Listing ----------------------------------------------------------------------------------


def day_bounds(day: date, tz_name: str) -> tuple[datetime, datetime]:
    """UTC start/end of a local calendar day (DST-aware: a day may last 23 or 25 hours)."""
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationFailed("Unknown time zone", details={"field": "tz"}) from exc
    start = datetime.combine(day, time.min, tz)
    end = datetime.combine(day + timedelta(days=1), time.min, tz)
    return start.astimezone(UTC), end.astimezone(UTC)


async def list_entries(
    session: AsyncSession,
    membership: Membership,
    *,
    start: datetime | None,
    end: datetime | None,
    user_id: uuid.UUID | None,
    everyone: bool,
    project_id: uuid.UUID | None,
    task_id: uuid.UUID | None,
    tag_id: uuid.UUID | None,
    cursor: str | None,
    limit: int,
) -> Page[TimeEntryOut]:
    stmt = select(TimeEntry).where(
        TimeEntry.org_id == membership.org_id, TimeEntry.deleted_at.is_(None)
    )
    if everyone or (user_id is not None and user_id != membership.user_id):
        if not membership.has_role(Role.MANAGER):
            raise Forbidden("Only managers can see other people's entries")
        if user_id is not None:
            stmt = stmt.where(TimeEntry.user_id == user_id)
    else:
        stmt = stmt.where(TimeEntry.user_id == membership.user_id)
    if start is not None:
        stmt = stmt.where(TimeEntry.started_at >= start)
    if end is not None:
        stmt = stmt.where(TimeEntry.started_at < end)
    if project_id is not None:
        stmt = stmt.where(TimeEntry.project_id == project_id)
    if task_id is not None:
        stmt = stmt.where(TimeEntry.task_id == task_id)
    if tag_id is not None:
        stmt = stmt.where(
            TimeEntry.id.in_(
                select(time_entry_tags.c.time_entry_id).where(time_entry_tags.c.tag_id == tag_id)
            )
        )
    stmt = paginate(
        stmt,
        TimeEntry.started_at,
        TimeEntry.id,
        cursor,
        limit,
        descending=True,
        parse=datetime.fromisoformat,
    )
    rows, next_cursor = split_page(list(await session.scalars(stmt)), limit, "started_at")
    tags = await _tag_map(session, [row.id for row in rows])
    refs = await _refs(session, rows)
    now = utcnow()
    return Page[TimeEntryOut](
        items=[_out(row, tags[row.id], refs, now) for row in rows], next_cursor=next_cursor
    )
