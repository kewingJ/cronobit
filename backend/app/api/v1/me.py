from fastapi import APIRouter

from app.core.deps import CurrentUser, SessionDep
from app.schemas.auth import MeOut, MePatch
from app.services import users as user_service

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=MeOut)
async def get_me(user: CurrentUser, session: SessionDep) -> MeOut:
    return await user_service.me(session, user)


@router.patch("", response_model=MeOut)
async def patch_me(data: MePatch, user: CurrentUser, session: SessionDep) -> MeOut:
    return await user_service.update_me(session, user, data)
