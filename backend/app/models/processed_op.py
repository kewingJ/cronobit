import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProcessedOp(Base):
    """Offline operations already applied, so a retried `opId` is never applied twice."""

    __tablename__ = "processed_ops"

    op_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    entity_id: Mapped[uuid.UUID]
    status: Mapped[str] = mapped_column(String(20))
    error_code: Mapped[str | None] = mapped_column(String(50))
    processed_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
