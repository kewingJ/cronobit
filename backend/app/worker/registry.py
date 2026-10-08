from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job
from app.worker.jobs.cleanup_tokens import cleanup_tokens
from app.worker.jobs.jira import delete_worklog, push_worklog, start_jira_issue

# A handler gets its job too: it can check `job.attempts` to decide when to give up.
JobHandler = Callable[[AsyncSession, dict[str, Any], Job], Awaitable[None]]


HANDLERS: dict[str, JobHandler] = {
    "cleanup_tokens": cleanup_tokens,
    "push_worklog": push_worklog,
    "delete_worklog": delete_worklog,
    "start_jira_issue": start_jira_issue,
}
