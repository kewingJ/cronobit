"""worklog sync and preferences

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-07 16:32:56.862607+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


OLD_STATUSES = "'none', 'pending', 'synced', 'error', 'skipped'"
NEW_STATUSES = "'none', 'pending', 'queued', 'synced', 'error', 'skipped'"


def _status_check(values: str) -> None:
    # Autogenerate does not see new values of a non-native enum: the CHECK is replaced by hand.
    op.drop_constraint(op.f("ck_time_entries_jira_sync_status"), "time_entries", type_="check")
    op.create_check_constraint(
        op.f("ck_time_entries_jira_sync_status"),
        "time_entries",
        f"jira_sync_status IN ({values})",
    )


def upgrade() -> None:
    _status_check(NEW_STATUSES)
    op.add_column("time_entries", sa.Column("jira_issue_key", sa.String(length=50), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "preferences",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.execute(
        "UPDATE time_entries SET jira_sync_status = 'pending' WHERE jira_sync_status = 'queued'"
    )
    _status_check(OLD_STATUSES)
    op.drop_column("users", "preferences")
    op.drop_column("time_entries", "jira_issue_key")
