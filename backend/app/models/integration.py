import enum
import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPrimaryKey
from app.models.enums import str_enum


class IntegrationProvider(enum.StrEnum):
    JIRA_CLOUD = "jira_cloud"
    JIRA_DC = "jira_dc"


class IntegrationAuth(enum.StrEnum):
    API_TOKEN = "api_token"  # noqa: S105 (an auth method name, not a secret)
    OAUTH3LO = "oauth3lo"
    PAT = "pat"


class IntegrationStatus(enum.StrEnum):
    ACTIVE = "active"
    ERROR = "error"
    REAUTH_REQUIRED = "reauth_required"


class Integration(UUIDPrimaryKey, Timestamps, Base):
    """A person's own Jira connection (ADR 0006): worklogs go out under their name."""

    __tablename__ = "integrations"
    __table_args__ = (UniqueConstraint("org_id", "user_id", "provider"),)

    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    provider: Mapped[IntegrationProvider] = mapped_column(
        str_enum(IntegrationProvider, "integration_provider")
    )
    auth_type: Mapped[IntegrationAuth] = mapped_column(
        str_enum(IntegrationAuth, "integration_auth")
    )
    site_url: Mapped[str] = mapped_column(String(255))
    cloud_id: Mapped[str | None] = mapped_column(String(100))
    account_id: Mapped[str | None] = mapped_column(String(128))
    account_name: Mapped[str | None] = mapped_column(String(255))
    credentials_enc: Mapped[bytes] = mapped_column(LargeBinary)
    expires_at: Mapped[datetime | None]
    status: Mapped[IntegrationStatus] = mapped_column(
        str_enum(IntegrationStatus, "integration_status", length=30),
        server_default=IntegrationStatus.ACTIVE.value,
    )
    last_error: Mapped[str | None] = mapped_column(Text)
