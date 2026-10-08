import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentMembership, SessionDep
from app.core.pagination import CursorQuery, LimitQuery, Page
from app.schemas.catalog import TagIn, TagOut
from app.services import catalog

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("", response_model=Page[TagOut])
async def list_tags(
    membership: CurrentMembership,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    cursor: CursorQuery = None,
    limit: LimitQuery = 100,
) -> Page[TagOut]:
    return await catalog.list_tags(session, membership, q=q, cursor=cursor, limit=limit)


@router.post("", response_model=TagOut, status_code=status.HTTP_201_CREATED)
async def create_tag(data: TagIn, membership: CurrentMembership, session: SessionDep) -> TagOut:
    return await catalog.create_tag(session, membership, data)


@router.patch("/{tag_id}", response_model=TagOut)
async def rename_tag(
    tag_id: uuid.UUID, data: TagIn, membership: CurrentMembership, session: SessionDep
) -> TagOut:
    return await catalog.rename_tag(session, membership, tag_id, data)


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tag(tag_id: uuid.UUID, membership: CurrentMembership, session: SessionDep) -> None:
    """Deletes a tag (manager+). Entries keep their time; only the label goes away."""
    await catalog.delete_tag(session, membership, tag_id)
