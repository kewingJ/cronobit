from typing import Annotated

from fastapi import APIRouter, Depends

from app import __version__
from app.core.config import Settings, get_settings
from app.schemas.health import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
async def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthOut:
    return HealthOut(name="cronobit", version=__version__, mode=settings.app_mode)
