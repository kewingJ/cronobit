"""Reports. Time is stored in UTC; reports read it in the person's time zone.

Each entry counts only the part inside the requested range, split by local day, so an entry
that crosses midnight is shared between both days. Rounding (Phase 2) never touches the data.
"""

import csv
import io
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Forbidden, ValidationFailed
from app.models import Membership, Project, Role, Tag, Task, TimeEntry, User, time_entry_tags
from app.schemas.reports import DayTotal, GroupBy, ReportScope, SummaryOut, SummaryRow

MAX_RANGE_DAYS = 366
MAX_ENTRIES = 50_000


@dataclass
class Period:
    first: date
    last: date
    tz: ZoneInfo
    start: datetime  # UTC
    end: datetime  # UTC, exclusive


def period(first: date, last: date, tz_name: str) -> Period:
    if last < first:
        raise ValidationFailed("The end date must not be before the start date")
    if (last - first).days >= MAX_RANGE_DAYS:
        raise ValidationFailed(f"Reports cover at most {MAX_RANGE_DAYS} days")
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationFailed("Unknown time zone", details={"field": "tz"}) from exc
    start = datetime.combine(first, datetime.min.time(), tz).astimezone(UTC)
    end = datetime.combine(last + timedelta(days=1), datetime.min.time(), tz).astimezone(UTC)
    return Period(first, last, tz, start, end)


async def _entries(
    session: AsyncSession, membership: Membership, scope: ReportScope, span: Period
) -> list[TimeEntry]:
    stmt = select(TimeEntry).where(
        TimeEntry.org_id == membership.org_id,
        TimeEntry.deleted_at.is_(None),
        TimeEntry.started_at < span.end,
        or_(TimeEntry.ended_at.is_(None), TimeEntry.ended_at > span.start),
    )
    if scope.everyone or (scope.user_id and scope.user_id != membership.user_id):
        if not membership.has_role(Role.MANAGER):
            raise Forbidden("Only managers can see other people's time")
        if scope.user_id:
            stmt = stmt.where(TimeEntry.user_id == scope.user_id)
    else:
        stmt = stmt.where(TimeEntry.user_id == membership.user_id)
    if scope.project_id:
        stmt = stmt.where(TimeEntry.project_id == scope.project_id)
    if scope.task_id:
        stmt = stmt.where(TimeEntry.task_id == scope.task_id)
    if scope.tag_id:
        stmt = stmt.where(
            TimeEntry.id.in_(
                select(time_entry_tags.c.time_entry_id).where(
                    time_entry_tags.c.tag_id == scope.tag_id
                )
            )
        )
    return list(await session.scalars(stmt.order_by(TimeEntry.started_at).limit(MAX_ENTRIES)))


def split_by_day(entry: TimeEntry, span: Period, now: datetime) -> dict[date, int]:
    """Seconds of the entry inside the period, per local calendar day."""
    start = max(entry.started_at, span.start)
    end = min(entry.ended_at or now, span.end)
    seconds: dict[date, int] = defaultdict(int)
    cursor = start
    while cursor < end:
        local_day = cursor.astimezone(span.tz).date()
        next_midnight = datetime.combine(
            local_day + timedelta(days=1), datetime.min.time(), span.tz
        ).astimezone(UTC)
        chunk_end = min(end, next_midnight)
        seconds[local_day] += int((chunk_end - cursor).total_seconds())
        cursor = chunk_end
    return dict(seconds)


async def _tags_by_entry(
    session: AsyncSession, entry_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[uuid.UUID]]:
    tags: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    if entry_ids:
        rows = await session.execute(
            select(time_entry_tags.c.time_entry_id, time_entry_tags.c.tag_id).where(
                time_entry_tags.c.time_entry_id.in_(entry_ids)
            )
        )
        for entry_id, tag_id in rows:
            tags[entry_id].append(tag_id)
    return tags


async def summary(
    session: AsyncSession,
    membership: Membership,
    scope: ReportScope,
    span: Period,
    group_by: GroupBy,
    labels: dict[str, str],
) -> SummaryOut:
    entries = await _entries(session, membership, scope, span)
    now = datetime.now(UTC)
    per_day: dict[date, int] = defaultdict(int)
    groups: dict[str | None, list[int]] = defaultdict(lambda: [0, 0])  # [seconds, entries]
    tags = await _tags_by_entry(session, [e.id for e in entries]) if group_by == "tag" else {}

    for entry in entries:
        split = split_by_day(entry, span, now)
        seconds = sum(split.values())
        for day, value in split.items():
            per_day[day] += value
        if group_by == "day":
            for day, value in split.items():
                groups[day.isoformat()][0] += value
                groups[day.isoformat()][1] += 1
            continue
        if group_by == "tag":
            keys: list[str | None] = [str(t) for t in tags.get(entry.id, [])] or [None]
        else:
            ref = {"project": entry.project_id, "task": entry.task_id, "user": entry.user_id}[
                group_by
            ]
            keys = [str(ref) if ref else None]
        for key in keys:
            groups[key][0] += seconds
            groups[key][1] += 1

    names, colors = await _labels(session, group_by, [k for k in groups if k], labels)
    rows = [
        SummaryRow(
            key=key,
            label=names.get(key, labels["none"]) if key else labels["none"],
            seconds=value[0],
            entries=value[1],
            color=colors.get(key) if key else None,
        )
        for key, value in groups.items()
        if value[0] > 0
    ]
    rows.sort(key=lambda row: row.key or "" if group_by == "day" else -row.seconds)
    days = []
    cursor = span.first
    while cursor <= span.last:
        days.append(DayTotal(date=cursor, seconds=per_day.get(cursor, 0)))
        cursor += timedelta(days=1)
    return SummaryOut(
        from_date=span.first,
        to_date=span.last,
        tz=str(span.tz),
        group_by=group_by,
        total_seconds=sum(per_day.values()),
        rows=rows,
        days=days,
    )


async def _labels(
    session: AsyncSession, group_by: GroupBy, keys: list[str], labels: dict[str, str]
) -> tuple[dict[str, str], dict[str, str]]:
    names: dict[str, str] = {}
    colors: dict[str, str] = {}
    ids = [uuid.UUID(k) for k in keys] if group_by != "day" else []
    if group_by == "day":
        names = {k: k for k in keys}
    elif group_by == "project" and ids:
        for project in await session.scalars(select(Project).where(Project.id.in_(ids))):
            names[str(project.id)] = project.name
            colors[str(project.id)] = project.color
    elif group_by == "task" and ids:
        for task in await session.scalars(select(Task).where(Task.id.in_(ids))):
            names[str(task.id)] = (
                f"{task.external_key} · {task.title}" if task.external_key else task.title
            )
    elif group_by == "user" and ids:
        for user in await session.scalars(select(User).where(User.id.in_(ids))):
            names[str(user.id)] = user.name
    elif group_by == "tag" and ids:
        for tag in await session.scalars(select(Tag).where(Tag.id.in_(ids))):
            names[str(tag.id)] = tag.name
    return names, colors


CSV_HEADERS = {
    "es": [
        "Fecha", "Inicio", "Fin", "Duración", "Horas", "Persona", "Proyecto", "Tarea",
        "Clave Jira", "Descripción", "Tags", "Facturable", "Estado en Jira",
    ],
    "en": [
        "Date", "Start", "End", "Duration", "Hours", "Person", "Project", "Task",
        "Jira key", "Description", "Tags", "Billable", "Jira status",
    ],
}  # fmt: skip
YES_NO = {"es": ("Sí", "No"), "en": ("Yes", "No")}


# Spreadsheets run a cell starting with these as a formula (CSV injection): a description
# like "=HYPERLINK(...)" typed by anyone in the team would run on the manager's computer.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: str) -> str:
    """Free text for the CSV, neutralized so spreadsheets show it as text."""
    return f"'{value}" if value.startswith(FORMULA_PREFIXES) else value


def _hms(seconds: int) -> str:
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


async def export_csv(
    session: AsyncSession, membership: Membership, scope: ReportScope, span: Period, locale: str
) -> str:
    """One row per entry (local times). UTF-8 with BOM so Excel opens accents correctly."""
    lang = locale if locale in CSV_HEADERS else "es"
    entries = await _entries(session, membership, scope, span)
    users = {
        u.id: u.name
        for u in await session.scalars(
            select(User).where(User.id.in_({e.user_id for e in entries}))
        )
    }
    projects = {
        p.id: p.name
        for p in await session.scalars(
            select(Project).where(Project.id.in_({e.project_id for e in entries if e.project_id}))
        )
    }
    tasks = {
        t.id: t
        for t in await session.scalars(
            select(Task).where(Task.id.in_({e.task_id for e in entries if e.task_id}))
        )
    }
    tag_ids = await _tags_by_entry(session, [e.id for e in entries])
    all_tags = {
        t.id: t.name
        for t in await session.scalars(
            select(Tag).where(Tag.id.in_({t for ids in tag_ids.values() for t in ids}))
        )
    }
    now = datetime.now(UTC)
    yes, no = YES_NO[lang]

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADERS[lang])
    for entry in entries:
        start = entry.started_at.astimezone(span.tz)
        end = (entry.ended_at or now).astimezone(span.tz)
        seconds = int(((entry.ended_at or now) - entry.started_at).total_seconds())
        task = tasks.get(entry.task_id) if entry.task_id else None
        writer.writerow(
            [
                start.date().isoformat(),
                start.strftime("%H:%M"),
                end.strftime("%H:%M") if entry.ended_at else "",
                _hms(seconds),
                f"{seconds / 3600:.2f}",
                safe_cell(users.get(entry.user_id, "")),
                safe_cell(projects.get(entry.project_id, "") if entry.project_id else ""),
                safe_cell(task.title if task else ""),
                safe_cell((task.external_key or "") if task else ""),
                safe_cell(entry.description),
                safe_cell(", ".join(sorted(all_tags[t] for t in tag_ids.get(entry.id, [])))),
                yes if entry.billable else no,
                entry.jira_sync_status.value,
            ]
        )
    return "﻿" + buffer.getvalue()
