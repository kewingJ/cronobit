import enum
import uuid
from typing import Any

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPrimaryKey
from app.models.enums import str_enum


class TaskSource(enum.StrEnum):
    MANUAL = "manual"
    JIRA = "jira"


class Task(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "tasks"
    __table_args__ = (UniqueConstraint("org_id", "source", "external_id"),)

    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(Text)
    source: Mapped[TaskSource] = mapped_column(
        str_enum(TaskSource, "task_source"), server_default=TaskSource.MANUAL.value
    )
    status: Mapped[str | None] = mapped_column(String(100))
    external_key: Mapped[str | None] = mapped_column(String(50), index=True)
    external_id: Mapped[str | None] = mapped_column(String(50))
    external_url: Mapped[str | None] = mapped_column(String(500))
    external_meta: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    estimate_seconds: Mapped[int | None]
    archived: Mapped[bool] = mapped_column(server_default="false")
