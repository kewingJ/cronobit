import uuid
from typing import Annotated

from fastapi import APIRouter, Path, status

from app.core.deps import CurrentMembership, OptionalUser, SessionDep, SettingsDep
from app.schemas.team import (
    AcceptIn,
    AcceptOut,
    InvitationCreated,
    InvitationIn,
    InvitationOut,
    InvitationPreview,
)
from app.services import team

router = APIRouter(prefix="/invitations", tags=["invitations"])

Token = Annotated[str, Path(min_length=20, max_length=100)]


@router.post("", response_model=InvitationCreated, status_code=status.HTTP_201_CREATED)
async def create_invitation(
    data: InvitationIn, membership: CurrentMembership, session: SessionDep, settings: SettingsDep
) -> InvitationCreated:
    """Creates a single-use link valid for 7 days. The link is only returned here."""
    return await team.create_invitation(session, settings, membership, data)


@router.get("", response_model=list[InvitationOut])
async def list_invitations(
    membership: CurrentMembership, session: SessionDep
) -> list[InvitationOut]:
    return await team.list_invitations(session, membership)


@router.delete("/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invitation(
    invitation_id: uuid.UUID, membership: CurrentMembership, session: SessionDep
) -> None:
    await team.revoke_invitation(session, membership, invitation_id)


@router.get("/by-token/{token}", response_model=InvitationPreview)
async def preview_invitation(token: Token, session: SessionDep) -> InvitationPreview:
    """Public: what the invitation page shows before accepting."""
    return await team.preview_invitation(session, token)


@router.post("/by-token/{token}/accept", response_model=AcceptOut)
async def accept_invitation(
    token: Token,
    data: AcceptIn,
    user: OptionalUser,
    session: SessionDep,
    settings: SettingsDep,
) -> AcceptOut:
    """Signed in: joins with the current account. Otherwise: creates the account and signs in."""
    return await team.accept_invitation(session, settings, token, data, user)
