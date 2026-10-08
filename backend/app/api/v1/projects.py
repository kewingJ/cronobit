import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentMembership, SessionDep
from app.core.pagination import CursorQuery, LimitQuery, Page
from app.schemas.catalog import ProjectIn, ProjectOut, ProjectPatch
from app.services import catalog

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=Page[ProjectOut])
async def list_projects(
    membership: CurrentMembership,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    archived: bool = False,
    cursor: CursorQuery = None,
    limit: LimitQuery = 50,
) -> Page[ProjectOut]:
    return await catalog.list_projects(
        session, membership, q=q, archived=archived, cursor=cursor, limit=limit
    )


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    data: ProjectIn, membership: CurrentMembership, session: SessionDep
) -> ProjectOut:
    return await catalog.create_project(session, membership, data)


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: uuid.UUID, membership: CurrentMembership, session: SessionDep
) -> ProjectOut:
    return ProjectOut.model_validate(
        await catalog.get_project(session, membership.org_id, project_id)
    )


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: uuid.UUID, data: ProjectPatch, membership: CurrentMembership, session: SessionDep
) -> ProjectOut:
    """Edits or archives (`archived: true`) a project. Manager+."""
    return await catalog.update_project(session, membership, project_id, data)
