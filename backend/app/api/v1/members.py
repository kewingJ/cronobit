import uuid

from fastapi import APIRouter

from app.core.deps import CurrentMembership, SessionDep
from app.schemas.team import MemberOut, MemberPatch
from app.services import team

router = APIRouter(prefix="/members", tags=["members"])


@router.get("", response_model=list[MemberOut])
async def list_members(membership: CurrentMembership, session: SessionDep) -> list[MemberOut]:
    return await team.list_members(session, membership)


@router.patch("/{member_id}", response_model=MemberOut)
async def update_member(
    member_id: uuid.UUID, data: MemberPatch, membership: CurrentMembership, session: SessionDep
) -> MemberOut:
    """Changes a member's role or deactivates them (admin+; owner role only by owners)."""
    return await team.update_member(session, membership, member_id, data)
