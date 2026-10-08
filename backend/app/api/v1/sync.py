from fastapi import APIRouter

from app.core.deps import CurrentMembership, SessionDep
from app.schemas.time import SyncBatchIn, SyncBatchOut
from app.services import sync as sync_service

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("/batch", response_model=SyncBatchOut)
async def batch(
    data: SyncBatchIn, membership: CurrentMembership, session: SessionDep
) -> SyncBatchOut:
    """Applies queued offline operations in order. Idempotent per `op_id`; each result carries
    the canonical entity so the client replaces its local copy."""
    return await sync_service.apply_batch(session, membership, data.ops)
