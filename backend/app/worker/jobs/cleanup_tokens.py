from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job, LoginAttempt, ProcessedOp, RefreshToken

REVOKED_RETENTION = timedelta(days=7)
LOGIN_ATTEMPT_RETENTION = timedelta(days=1)
# Long enough for any device that was offline to retry its queue.
PROCESSED_OP_RETENTION = timedelta(days=30)


async def cleanup_tokens(session: AsyncSession, _: dict[str, Any], __: Job | None = None) -> None:
    """Deletes expired refresh tokens, old revoked ones, stale login attempts and old sync ops."""
    now = datetime.now(UTC)
    await session.execute(
        delete(RefreshToken).where(
            or_(
                RefreshToken.expires_at < now,
                RefreshToken.revoked_at < now - REVOKED_RETENTION,
            )
        )
    )
    await session.execute(
        delete(LoginAttempt).where(LoginAttempt.attempted_at < now - LOGIN_ATTEMPT_RETENTION)
    )
    await session.execute(
        delete(ProcessedOp).where(ProcessedOp.processed_at < now - PROCESSED_OP_RETENTION)
    )
