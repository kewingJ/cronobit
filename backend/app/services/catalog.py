"""Projects, tasks and tags. Every query is scoped to the caller's organization."""

import uuid
from typing import Any

from sqlalchemy import Select, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.pagination import Page, paginate, split_page
from app.core.permissions import ensure_role
from app.models import (
    Integration,
    IntegrationStatus,
    Membership,
    Project,
    Role,
    Tag,
    Task,
    TaskSource,
)
from app.schemas.catalog import (
    ProjectIn,
    ProjectOut,
    ProjectPatch,
    TagIn,
    TagOut,
    TaskIn,
    TaskOut,
    TaskPatch,
)


def _search(stmt: Select[Any], q: str | None, *columns: Any) -> Select[Any]:
    """Case-insensitive substring search on any of the columns (LIKE wildcards escaped)."""
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        stmt = stmt.where(or_(*(column.ilike(pattern, escape="\\") for column in columns)))
    return stmt


async def _commit_unique(session: AsyncSession, message: str) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise Conflict(message) from exc


# Projects ---------------------------------------------------------------------------------


async def get_project(session: AsyncSession, org_id: uuid.UUID, project_id: uuid.UUID) -> Project:
    project = await session.scalar(
        select(Project).where(Project.id == project_id, Project.org_id == org_id)
    )
    if project is None:
        raise NotFound("Project not found")
    return project


async def list_projects(
    session: AsyncSession,
    membership: Membership,
    *,
    q: str | None,
    archived: bool,
    cursor: str | None,
    limit: int,
) -> Page[ProjectOut]:
    stmt = select(Project).where(Project.org_id == membership.org_id, Project.archived == archived)
    stmt = paginate(_search(stmt, q, Project.name), Project.name, Project.id, cursor, limit)
    rows, next_cursor = split_page(list(await session.scalars(stmt)), limit, "name")
    return Page[ProjectOut](
        items=[ProjectOut.model_validate(row) for row in rows], next_cursor=next_cursor
    )


async def create_project(
    session: AsyncSession, membership: Membership, data: ProjectIn
) -> ProjectOut:
    ensure_role(membership, Role.MANAGER)
    project = Project(org_id=membership.org_id, **data.model_dump())
    session.add(project)
    await _commit_unique(session, "A project with that name or Jira key already exists")
    await session.refresh(project)
    return ProjectOut.model_validate(project)


async def update_project(
    session: AsyncSession, membership: Membership, project_id: uuid.UUID, data: ProjectPatch
) -> ProjectOut:
    ensure_role(membership, Role.MANAGER)
    project = await get_project(session, membership.org_id, project_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    await _commit_unique(session, "A project with that name or Jira key already exists")
    await session.refresh(project)
    return ProjectOut.model_validate(project)


# Tasks ------------------------------------------------------------------------------------


async def get_task(session: AsyncSession, org_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    task = await session.scalar(select(Task).where(Task.id == task_id, Task.org_id == org_id))
    if task is None:
        raise NotFound("Task not found")
    return task


async def _check_project(
    session: AsyncSession, org_id: uuid.UUID, project_id: uuid.UUID | None
) -> None:
    if project_id is None:
        return
    try:
        await get_project(session, org_id, project_id)
    except NotFound as exc:
        raise ValidationFailed("Project not found", details={"field": "project_id"}) from exc


async def list_tasks(
    session: AsyncSession,
    membership: Membership,
    *,
    q: str | None,
    project_id: uuid.UUID | None,
    archived: bool,
    cursor: str | None,
    limit: int,
    usable: bool = False,
) -> Page[TaskOut]:
    stmt = select(Task).where(Task.org_id == membership.org_id, Task.archived == archived)
    if usable and not await _has_active_jira(session, membership):
        # Without their own Jira connection a person cannot log work on Jira issues.
        stmt = stmt.where(Task.source != TaskSource.JIRA)
    if project_id:
        stmt = stmt.where(Task.project_id == project_id)
    stmt = _search(stmt, q, Task.title, Task.external_key)
    stmt = paginate(stmt, Task.title, Task.id, cursor, limit)
    rows, next_cursor = split_page(list(await session.scalars(stmt)), limit, "title")
    return Page[TaskOut](
        items=[TaskOut.model_validate(row) for row in rows], next_cursor=next_cursor
    )


async def create_task(session: AsyncSession, membership: Membership, data: TaskIn) -> TaskOut:
    await _check_project(session, membership.org_id, data.project_id)
    task = Task(org_id=membership.org_id, **data.model_dump())
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return TaskOut.model_validate(task)


async def update_task(
    session: AsyncSession, membership: Membership, task_id: uuid.UUID, data: TaskPatch
) -> TaskOut:
    task = await get_task(session, membership.org_id, task_id)
    changes = data.model_dump(exclude_unset=True)
    if task.source == TaskSource.JIRA and changes.keys() & {"title", "project_id"}:
        # Jira owns these: they are refreshed from the issue, so reports stay traceable.
        raise ValidationFailed("Tasks from Jira are edited in Jira", details={"field": "title"})
    if "project_id" in changes:
        await _check_project(session, membership.org_id, changes["project_id"])
    for field, value in changes.items():
        setattr(task, field, value)
    await session.commit()
    await session.refresh(task)
    return TaskOut.model_validate(task)


async def _has_active_jira(session: AsyncSession, membership: Membership) -> bool:
    found = await session.scalar(
        select(Integration.id).where(
            Integration.org_id == membership.org_id,
            Integration.user_id == membership.user_id,
            Integration.status == IntegrationStatus.ACTIVE,
        )
    )
    return found is not None


# Tags -------------------------------------------------------------------------------------


async def list_tags(
    session: AsyncSession, membership: Membership, *, q: str | None, cursor: str | None, limit: int
) -> Page[TagOut]:
    stmt = _search(select(Tag).where(Tag.org_id == membership.org_id), q, Tag.name)
    stmt = paginate(stmt, Tag.name, Tag.id, cursor, limit)
    rows, next_cursor = split_page(list(await session.scalars(stmt)), limit, "name")
    return Page[TagOut](items=[TagOut.model_validate(row) for row in rows], next_cursor=next_cursor)


async def create_tag(session: AsyncSession, membership: Membership, data: TagIn) -> TagOut:
    tag = Tag(org_id=membership.org_id, name=data.name.strip())
    session.add(tag)
    await _commit_unique(session, "A tag with that name already exists")
    return TagOut.model_validate(tag)


async def rename_tag(
    session: AsyncSession, membership: Membership, tag_id: uuid.UUID, data: TagIn
) -> TagOut:
    tag = await session.scalar(select(Tag).where(Tag.id == tag_id, Tag.org_id == membership.org_id))
    if tag is None:
        raise NotFound("Tag not found")
    tag.name = data.name.strip()
    await _commit_unique(session, "A tag with that name already exists")
    return TagOut.model_validate(tag)


async def delete_tag(session: AsyncSession, membership: Membership, tag_id: uuid.UUID) -> None:
    ensure_role(membership, Role.MANAGER)
    tag = await session.scalar(select(Tag).where(Tag.id == tag_id, Tag.org_id == membership.org_id))
    if tag is None:
        raise NotFound("Tag not found")
    await session.delete(tag)
    await session.commit()
