"""mark existing finished entries on Jira tasks as pending

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-07 20:40:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Entries tracked before worklog sync existed: offer them for review instead of losing them.
    op.execute(
        """
        UPDATE time_entries AS e
        SET jira_sync_status = 'pending'
        FROM tasks AS t
        WHERE e.task_id = t.id
          AND t.source = 'jira'
          AND e.ended_at IS NOT NULL
          AND e.deleted_at IS NULL
          AND e.jira_sync_status = 'none'
        """
    )


def downgrade() -> None:
    # Data-only migration: statuses set by it cannot be told apart later; nothing to undo.
    pass
