import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, status
from pydantic import AwareDatetime

from app.core.deps import CurrentMembership, SessionDep
from app.core.errors import ValidationFailed
from app.core.pagination import CursorQuery, LimitQuery, Page
from app.schemas.jira import PushOut
from app.schemas.time import EntryCreate, EntryPatch, StartIn, StopIn, TimeEntryOut
from app.services import jira as jira_service
from app.services import time as time_service

router = APIRouter(prefix="/time-entries", tags=["time-entries"])


@router.get("", response_model=Page[TimeEntryOut])
async def list_entries(
    membership: CurrentMembership,
    session: SessionDep,
    from_: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    to: AwareDatetime | None = None,
    day: Annotated[date | None, Query(alias="date")] = None,
    tz: Annotated[str, Query(max_length=64)] = "UTC",
    user_id: uuid.UUID | None = None,
    everyone: bool = False,
    project_id: uuid.UUID | None = None,
    task_id: uuid.UUID | None = None,
    tag_id: uuid.UUID | None = None,
    cursor: CursorQuery = None,
    limit: LimitQuery = 50,
) -> Page[TimeEntryOut]:
    """Most recent first. Filter by `from`/`to` (UTC instants) or by a local `date` + `tz`.
    `user_id`/`everyone` need manager+."""
    if day is not None:
        if from_ is not None or to is not None:
            raise ValidationFailed("Use either date or from/to, not both")
        from_, to = time_service.day_bounds(day, tz)
    return await time_service.list_entries(
        session,
        membership,
        start=from_,
        end=to,
        user_id=user_id,
        everyone=everyone,
        project_id=project_id,
        task_id=task_id,
        tag_id=tag_id,
        cursor=cursor,
        limit=limit,
    )


@router.get("/current", response_model=TimeEntryOut | None)
async def current(membership: CurrentMembership, session: SessionDep) -> TimeEntryOut | None:
    """The running entry, or `null`."""
    return await time_service.current(session, membership)


@router.post("/start", response_model=TimeEntryOut, status_code=status.HTTP_201_CREATED)
async def start(data: StartIn, membership: CurrentMembership, session: SessionDep) -> TimeEntryOut:
    """Starts a timer; a running one is stopped at the same instant."""
    return await time_service.start(session, membership, data)


@router.post("/current/stop", response_model=TimeEntryOut)
async def stop(data: StopIn, membership: CurrentMembership, session: SessionDep) -> TimeEntryOut:
    return await time_service.stop_current(session, membership, data)


@router.post("", response_model=TimeEntryOut, status_code=status.HTTP_201_CREATED)
async def create(
    data: EntryCreate, membership: CurrentMembership, session: SessionDep
) -> TimeEntryOut:
    """Adds a finished entry by hand."""
    return await time_service.create(session, membership, data)


@router.get("/{entry_id}", response_model=TimeEntryOut)
async def get(
    entry_id: uuid.UUID, membership: CurrentMembership, session: SessionDep
) -> TimeEntryOut:
    return await time_service.get(session, membership, entry_id)


@router.patch("/{entry_id}", response_model=TimeEntryOut)
async def update(
    entry_id: uuid.UUID, data: EntryPatch, membership: CurrentMembership, session: SessionDep
) -> TimeEntryOut:
    return await time_service.update(session, membership, entry_id, data)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove(entry_id: uuid.UUID, membership: CurrentMembership, session: SessionDep) -> None:
    """Soft delete: the entry disappears from lists and reports."""
    await time_service.remove(session, membership, entry_id)


@router.post("/{entry_id}/push-to-jira", response_model=PushOut)
async def push_to_jira(
    entry_id: uuid.UUID, membership: CurrentMembership, session: SessionDep
) -> PushOut:
    """Sends one entry to Jira as a worklog (same rules as `POST /jira/push`)."""
    return await jira_service.push(session, membership, [entry_id])
