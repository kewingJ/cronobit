"""jira integrations

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-07 06:30:15.203721+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "integrations",
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "provider",
            sa.Enum(
                "jira_cloud",
                "jira_dc",
                name="integration_provider",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "auth_type",
            sa.Enum(
                "api_token",
                "oauth3lo",
                "pat",
                name="integration_auth",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("site_url", sa.String(length=255), nullable=False),
        sa.Column("cloud_id", sa.String(length=100), nullable=True),
        sa.Column("account_id", sa.String(length=128), nullable=True),
        sa.Column("account_name", sa.String(length=255), nullable=True),
        sa.Column("credentials_enc", sa.LargeBinary(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "active",
                "error",
                "reauth_required",
                name="integration_status",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            server_default="active",
            nullable=False,
        ),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_integrations_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_integrations_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_integrations")),
        sa.UniqueConstraint(
            "org_id", "user_id", "provider", name=op.f("uq_integrations_org_id_user_id_provider")
        ),
    )
    op.create_index(op.f("ix_integrations_org_id"), "integrations", ["org_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_integrations_org_id"), table_name="integrations")
    op.drop_table("integrations")
