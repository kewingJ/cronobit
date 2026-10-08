import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Index,
    String,
    Table,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPrimaryKey
from app.models.enums import str_enum


class EntrySource(enum.StrEnum):
    EXTENSION = "extension"
    WEB = "web"
    MANUAL = "manual"
    IMPORT = "import"


class JiraSyncStatus(enum.StrEnum):
    NONE = "none"  # not linked to a Jira issue
    PENDING = "pending"  # linked and finished; waiting for the person to send it
    QUEUED = "queued"  # a worker job is sending it
    SYNCED = "synced"
    ERROR = "error"
    SKIPPED = "skipped"  # under a minute: Jira rejects worklogs shorter than 60 s


time_entry_tags = Table(
    "time_entry_tags",
    Base.metadata,
    Column(
        "time_entry_id",
        ForeignKey("time_entries.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class TimeEntry(UUIDPrimaryKey, Timestamps, Base):
    """Time is stored in UTC; the running duration is always `now - started_at`."""

    __tablename__ = "time_entries"
    __table_args__ = (
        # One running timer per user.
        Index(
            "uq_time_entries_running_per_user",
            "user_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL AND deleted_at IS NULL"),
        ),
        Index("ix_time_entries_org_user_started", "org_id", "user_id", "started_at"),
        CheckConstraint("ended_at IS NULL OR ended_at > started_at", name="ended_after_started"),
    )

    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), index=True
    )
    description: Mapped[str] = mapped_column(Text, server_default="")
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    billable: Mapped[bool] = mapped_column(server_default="false")
    source: Mapped[EntrySource] = mapped_column(
        str_enum(EntrySource, "entry_source"), server_default=EntrySource.WEB.value
    )
    jira_sync_status: Mapped[JiraSyncStatus] = mapped_column(
        str_enum(JiraSyncStatus, "jira_sync_status"), server_default=JiraSyncStatus.NONE.value
    )
    jira_worklog_id: Mapped[str | None] = mapped_column(String(50))
    # Issue the worklog lives in (the entry's task may change after sending).
    jira_issue_key: Mapped[str | None] = mapped_column(String(50))
    jira_synced_at: Mapped[datetime | None]
    jira_last_error: Mapped[str | None] = mapped_column(Text)
    # Last-write-wins between devices compares this, not the server's updated_at.
    client_updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
    deleted_at: Mapped[datetime | None]
