from fastapi import APIRouter, status

from app.core.deps import CurrentUser, SessionDep
from app.schemas.team import OrgIn, OrgOut
from app.services import team

router = APIRouter(prefix="/orgs", tags=["orgs"])


@router.get("", response_model=list[OrgOut])
async def list_orgs(user: CurrentUser, session: SessionDep) -> list[OrgOut]:
    return await team.list_orgs(session, user)


@router.post("", response_model=OrgOut, status_code=status.HTTP_201_CREATED)
async def create_org(data: OrgIn, user: CurrentUser, session: SessionDep) -> OrgOut:
    """Creates an organization with the caller as owner."""
    return await team.create_org(session, user, data)
