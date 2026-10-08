import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentMembership, SessionDep
from app.core.pagination import CursorQuery, LimitQuery, Page
from app.schemas.catalog import TaskIn, TaskOut, TaskPatch
from app.services import catalog

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=Page[TaskOut])
async def list_tasks(
    membership: CurrentMembership,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    project_id: uuid.UUID | None = None,
    archived: bool = False,
    usable: bool = False,
    cursor: CursorQuery = None,
    limit: LimitQuery = 50,
) -> Page[TaskOut]:
    """`usable=true` hides Jira tasks when the caller has no active Jira connection
    (the task picker of the extension)."""
    return await catalog.list_tasks(
        session,
        membership,
        q=q,
        project_id=project_id,
        archived=archived,
        cursor=cursor,
        limit=limit,
        usable=usable,
    )


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(data: TaskIn, membership: CurrentMembership, session: SessionDep) -> TaskOut:
    return await catalog.create_task(session, membership, data)


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(
    task_id: uuid.UUID, membership: CurrentMembership, session: SessionDep
) -> TaskOut:
    return TaskOut.model_validate(await catalog.get_task(session, membership.org_id, task_id))


@router.patch("/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: uuid.UUID, data: TaskPatch, membership: CurrentMembership, session: SessionDep
) -> TaskOut:
    return await catalog.update_task(session, membership, task_id, data)
