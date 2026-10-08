import uuid

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPrimaryKey

DEFAULT_PROJECT_COLOR = "#3A3DAF"


class Project(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("org_id", "name"),
        Index(
            "uq_projects_org_id_jira_project_key",
            "org_id",
            "jira_project_key",
            unique=True,
            postgresql_where=text("jira_project_key IS NOT NULL"),
        ),
    )

    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    color: Mapped[str] = mapped_column(String(7), server_default=DEFAULT_PROJECT_COLOR)
    billable: Mapped[bool] = mapped_column(server_default="false")
    estimate_seconds: Mapped[int | None]
    hourly_rate_cents: Mapped[int | None]
    jira_project_key: Mapped[str | None] = mapped_column(String(50))
    archived: Mapped[bool] = mapped_column(server_default="false")
