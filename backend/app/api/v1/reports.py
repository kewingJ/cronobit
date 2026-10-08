import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import Response

from app.core.deps import CurrentMembership, CurrentUser, SessionDep
from app.schemas.reports import GroupBy, ReportScope, SummaryOut
from app.services import reports

router = APIRouter(prefix="/reports", tags=["reports"])

LABELS = {
    "es": {"none": "Sin asignar"},
    "en": {"none": "Unassigned"},
}


def _scope(
    user_id: uuid.UUID | None,
    everyone: bool,
    project_id: uuid.UUID | None,
    task_id: uuid.UUID | None,
    tag_id: uuid.UUID | None,
) -> ReportScope:
    return ReportScope(
        user_id=user_id,
        everyone=everyone,
        project_id=project_id,
        task_id=task_id,
        tag_id=tag_id,
    )


@router.get("/summary", response_model=SummaryOut)
async def summary(
    membership: CurrentMembership,
    user: CurrentUser,
    session: SessionDep,
    from_: Annotated[date, Query(alias="from")],
    to: date,
    group_by: GroupBy = "project",
    tz: Annotated[str | None, Query(max_length=64)] = None,
    user_id: uuid.UUID | None = None,
    everyone: bool = False,
    project_id: uuid.UUID | None = None,
    task_id: uuid.UUID | None = None,
    tag_id: uuid.UUID | None = None,
) -> SummaryOut:
    """Time per group between two local dates (inclusive), with a total per day.
    `tz` defaults to the caller's time zone; `user_id`/`everyone` need manager+."""
    span = reports.period(from_, to, tz or user.timezone)
    return await reports.summary(
        session,
        membership,
        _scope(user_id, everyone, project_id, task_id, tag_id),
        span,
        group_by,
        LABELS.get(user.locale, LABELS["es"]),
    )


@router.get(
    "/export.csv",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}},
)
async def export_csv(
    membership: CurrentMembership,
    user: CurrentUser,
    session: SessionDep,
    from_: Annotated[date, Query(alias="from")],
    to: date,
    tz: Annotated[str | None, Query(max_length=64)] = None,
    user_id: uuid.UUID | None = None,
    everyone: bool = False,
    project_id: uuid.UUID | None = None,
    task_id: uuid.UUID | None = None,
    tag_id: uuid.UUID | None = None,
) -> Response:
    """One row per entry, headers in the caller's language."""
    span = reports.period(from_, to, tz or user.timezone)
    content = await reports.export_csv(
        session,
        membership,
        _scope(user_id, everyone, project_id, task_id, tag_id),
        span,
        user.locale,
    )
    filename = f"cronobit-{from_.isoformat()}_{to.isoformat()}.csv"
    return Response(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
