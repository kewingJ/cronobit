from typing import TYPE_CHECKING, Any

from sqlalchemy import String
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPrimaryKey

if TYPE_CHECKING:
    from app.models.membership import Membership


class User(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    timezone: Mapped[str] = mapped_column(String(64), server_default="UTC")
    locale: Mapped[str] = mapped_column(String(10), server_default="es")
    theme: Mapped[str] = mapped_column(String(10), server_default="system")
    # Personal switches, e.g. {"jira_auto_in_progress": true}.
    preferences: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")

    memberships: Mapped[list["Membership"]] = relationship(back_populates="user")
