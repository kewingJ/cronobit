import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Path, Query, status
from pydantic import AwareDatetime

from app.core.deps import CurrentMembership, SessionDep, SettingsDep
from app.schemas.catalog import TaskOut
from app.schemas.jira import (
    ConnectionIn,
    ConnectionOut,
    ImportOut,
    PushIn,
    PushOut,
    TransitionIn,
    TransitionOut,
)
from app.schemas.time import TimeEntryOut
from app.services import jira as jira_service
from app.services import time as time_service
from app.services import worklogs

router = APIRouter(prefix="/jira", tags=["jira"])


@router.post("/connections", response_model=ConnectionOut, status_code=status.HTTP_201_CREATED)
async def connect(
    data: ConnectionIn, membership: CurrentMembership, session: SessionDep, settings: SettingsDep
) -> ConnectionOut:
    """Connects (or replaces) the caller's own Jira account. The token is checked against
    Jira, then stored encrypted; it is never returned."""
    return await jira_service.connect(session, settings, membership, data)


@router.get("/connections", response_model=list[ConnectionOut])
async def list_connections(
    membership: CurrentMembership, session: SessionDep
) -> list[ConnectionOut]:
    """The caller's own connection (empty list when not connected)."""
    return await jira_service.list_connections(session, membership)


@router.get("/connections/test", response_model=ConnectionOut)
async def test_connection(
    membership: CurrentMembership, session: SessionDep, settings: SettingsDep
) -> ConnectionOut:
    return await jira_service.test_connection(session, settings, membership)


@router.delete("/connections/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_connection(
    connection_id: uuid.UUID, membership: CurrentMembership, session: SessionDep
) -> None:
    await jira_service.delete_connection(session, membership, connection_id)


@router.post("/import-my-issues", response_model=ImportOut)
async def import_my_issues(
    membership: CurrentMembership, session: SessionDep, settings: SettingsDep
) -> ImportOut:
    """Imports the caller's open assigned issues (up to 200) as tasks."""
    return await jira_service.import_my_issues(session, settings, membership)


@router.get("/issues/{key}", response_model=TaskOut)
async def resolve_issue(
    key: Annotated[str, Path(max_length=50)],
    membership: CurrentMembership,
    session: SessionDep,
    settings: SettingsDep,
) -> TaskOut:
    """The task for a Jira issue key (created or refreshed from Jira when needed)."""
    return await jira_service.resolve_issue(session, settings, membership, key)


@router.get("/pending", response_model=list[TimeEntryOut])
async def pending(
    membership: CurrentMembership,
    session: SessionDep,
    from_: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    to: AwareDatetime | None = None,
) -> list[TimeEntryOut]:
    """The caller's entries to review before sending (pending, being sent, failed or too
    short). Defaults to the last 30 days."""
    start: datetime | None = from_
    entries = await worklogs.pending_entries(session, membership, start, to)
    return await time_service.entries_out(session, entries)


@router.post("/push", response_model=PushOut)
async def push(data: PushIn, membership: CurrentMembership, session: SessionDep) -> PushOut:
    """Sends the selected entries to Jira as worklogs (in the background). Entries under a
    minute are marked skipped: Jira rejects worklogs shorter than 60 seconds."""
    return await jira_service.push(session, membership, data.entry_ids)


@router.get("/issues/{key}/transitions", response_model=list[TransitionOut])
async def transitions(
    key: Annotated[str, Path(max_length=50)],
    membership: CurrentMembership,
    session: SessionDep,
    settings: SettingsDep,
) -> list[TransitionOut]:
    return await jira_service.list_transitions(session, settings, membership, key)


@router.post("/issues/{key}/transitions", response_model=TaskOut)
async def transition(
    key: Annotated[str, Path(max_length=50)],
    data: TransitionIn,
    membership: CurrentMembership,
    session: SessionDep,
    settings: SettingsDep,
) -> TaskOut:
    """Moves the issue to another status with the caller's own Jira account."""
    return await jira_service.transition_issue(
        session, settings, membership, key, data.transition_id
    )
