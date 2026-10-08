"""time entries and sync

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-07 05:16:12.506511+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "processed_ops",
        sa.Column("op_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("error_code", sa.String(length=50), nullable=True),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_processed_ops_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("op_id", name=op.f("pk_processed_ops")),
    )
    op.create_index(
        op.f("ix_processed_ops_processed_at"), "processed_ops", ["processed_at"], unique=False
    )
    op.create_index(op.f("ix_processed_ops_user_id"), "processed_ops", ["user_id"], unique=False)
    op.create_table(
        "time_entries",
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("task_id", sa.Uuid(), nullable=True),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("billable", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "source",
            sa.Enum(
                "extension",
                "web",
                "manual",
                "import",
                name="entry_source",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            server_default="web",
            nullable=False,
        ),
        sa.Column(
            "jira_sync_status",
            sa.Enum(
                "none",
                "pending",
                "synced",
                "error",
                "skipped",
                name="jira_sync_status",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            server_default="none",
            nullable=False,
        ),
        sa.Column("jira_worklog_id", sa.String(length=50), nullable=True),
        sa.Column("jira_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("jira_last_error", sa.Text(), nullable=True),
        sa.Column(
            "client_updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "ended_at IS NULL OR ended_at > started_at",
            name=op.f("ck_time_entries_ended_after_started"),
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_time_entries_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name=op.f("fk_time_entries_project_id_projects"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            name=op.f("fk_time_entries_task_id_tasks"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_time_entries_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_time_entries")),
    )
    op.create_index(
        "ix_time_entries_org_user_started",
        "time_entries",
        ["org_id", "user_id", "started_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_time_entries_project_id"), "time_entries", ["project_id"], unique=False
    )
    op.create_index(op.f("ix_time_entries_task_id"), "time_entries", ["task_id"], unique=False)
    op.create_index(
        "uq_time_entries_running_per_user",
        "time_entries",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL AND deleted_at IS NULL"),
    )
    op.create_table(
        "time_entry_tags",
        sa.Column("time_entry_id", sa.Uuid(), nullable=False),
        sa.Column("tag_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_time_entry_tags_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["time_entry_id"],
            ["time_entries.id"],
            name=op.f("fk_time_entry_tags_time_entry_id_time_entries"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("time_entry_id", "tag_id", name=op.f("pk_time_entry_tags")),
    )
    op.create_index(op.f("ix_time_entry_tags_tag_id"), "time_entry_tags", ["tag_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_time_entry_tags_tag_id"), table_name="time_entry_tags")
    op.drop_table("time_entry_tags")
    op.drop_index(
        "uq_time_entries_running_per_user",
        table_name="time_entries",
        postgresql_where=sa.text("ended_at IS NULL AND deleted_at IS NULL"),
    )
    op.drop_index(op.f("ix_time_entries_task_id"), table_name="time_entries")
    op.drop_index(op.f("ix_time_entries_project_id"), table_name="time_entries")
    op.drop_index("ix_time_entries_org_user_started", table_name="time_entries")
    op.drop_table("time_entries")
    op.drop_index(op.f("ix_processed_ops_user_id"), table_name="processed_ops")
    op.drop_index(op.f("ix_processed_ops_processed_at"), table_name="processed_ops")
    op.drop_table("processed_ops")
