"""Offline sync: the extension sends its queued operations in order.

Each operation runs in its own savepoint, so one rejected operation never undoes the rest.
Operations are deduplicated by `op_id`, and edits use last-write-wins on `client_updated_at`.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, NotFound, ValidationFailed
from app.models import Membership, ProcessedOp, TimeEntry
from app.schemas.time import (
    EntryCreate,
    EntryPatch,
    StartIn,
    StopIn,
    SyncBatchOut,
    SyncError,
    SyncOp,
    SyncResult,
    SyncStatus,
    TimeEntryOut,
)
from app.services import time as time_service


def _parse[M: BaseModel](model: type[M], payload: dict[str, Any], **extra: Any) -> M:
    try:
        return model.model_validate({**payload, **extra})
    except ValidationError as exc:
        details = {"errors": exc.errors(include_url=False, include_context=False)}
        raise ValidationFailed("Invalid operation payload", details=details) from exc


async def _own_entry(session: AsyncSession, membership: Membership, op: SyncOp) -> TimeEntry:
    entry = await session.scalar(
        select(TimeEntry)
        .where(
            TimeEntry.id == op.entity_id,
            TimeEntry.user_id == membership.user_id,
            TimeEntry.org_id == membership.org_id,
        )
        .with_for_update()
    )
    if entry is None:
        raise NotFound("Time entry not found")
    return entry


async def _apply(
    session: AsyncSession, membership: Membership, op: SyncOp, now: datetime
) -> tuple[SyncStatus, TimeEntry | None]:
    stamp = {"client_updated_at": op.client_updated_at}
    if op.op == "start":
        data = _parse(StartIn, op.payload, id=op.entity_id, **stamp)
        return "applied", await time_service._start(session, membership, data, now)
    if op.op == "create":
        data_create = _parse(EntryCreate, op.payload, id=op.entity_id, **stamp)
        return "applied", await time_service._create(session, membership, data_create, now)

    entry = await _own_entry(session, membership, op)
    if entry.deleted_at is not None:
        return "stale", entry
    if op.op == "stop":
        if entry.ended_at is not None:
            return "stale", entry
        data_stop = _parse(StopIn, op.payload, **stamp)
        return "applied", await time_service._stop_entry(session, entry, data_stop, now)
    if time_service.is_stale(entry, op.client_updated_at):
        return "stale", entry
    if op.op == "update":
        data_patch = _parse(EntryPatch, op.payload, **stamp)
        return "applied", await time_service._update(session, membership, entry, data_patch, now)
    await time_service._delete(session, entry, op.client_updated_at, now)
    return "applied", entry


async def _entity_out(
    session: AsyncSession, membership: Membership, entity_id: Any
) -> TimeEntryOut | None:
    entry = await session.scalar(
        select(TimeEntry).where(TimeEntry.id == entity_id, TimeEntry.user_id == membership.user_id)
    )
    return None if entry is None else await time_service.to_out(session, entry)


async def apply_batch(
    session: AsyncSession, membership: Membership, ops: list[SyncOp]
) -> SyncBatchOut:
    now = time_service.utcnow()
    outcomes: list[tuple[SyncOp, SyncStatus, SyncError | None]] = []

    for op in ops:
        previous = await session.get(ProcessedOp, op.op_id)
        if previous is not None:
            error = (
                SyncError(code=previous.error_code, message="Rejected earlier")
                if previous.error_code
                else None
            )
            outcomes.append((op, "duplicate", error))
            continue

        status: SyncStatus
        error = None
        try:
            async with session.begin_nested():
                status, _ = await _apply(session, membership, op, now)
        except DomainError as exc:
            status, error = "error", SyncError(code=exc.code, message=exc.message)

        session.add(
            ProcessedOp(
                op_id=op.op_id,
                user_id=membership.user_id,
                entity_id=op.entity_id,
                status=status,
                error_code=error.code if error else None,
            )
        )
        await session.flush()
        outcomes.append((op, status, error))

    await session.commit()
    results = [
        SyncResult(
            op_id=op.op_id,
            status=status,
            entity=await _entity_out(session, membership, op.entity_id),
            error=error,
        )
        for op, status, error in outcomes
    ]
    return SyncBatchOut(results=results, current=await time_service.current(session, membership))
