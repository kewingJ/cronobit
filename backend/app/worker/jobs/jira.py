"""Jira jobs: worklogs and issue transitions, with each person's own connection."""

import contextlib
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import decrypt_json
from app.core.logging import get_logger
from app.integrations.jira.base import (
    JiraAuthError,
    JiraClient,
    JiraError,
    JiraNotFound,
    JiraRateLimited,
    JiraUnavailable,
)
from app.integrations.jira.cloud_api_token import JiraCloudApiTokenClient
from app.models import Integration, IntegrationStatus, JiraSyncStatus, Job, TimeEntry
from app.services.worklogs import (
    MIN_WORKLOG_SECONDS,
    active_integration,
    duration_seconds,
    jira_task,
)
from app.worker.errors import RetryLater

logger = get_logger("cronobit.jobs.jira")


def _client(integration: Integration) -> JiraClient:
    credentials = decrypt_json(get_settings(), integration.credentials_enc)
    return JiraCloudApiTokenClient(
        integration.site_url, credentials["email"], credentials["api_token"]
    )


def _fail(entry: TimeEntry, message: str) -> None:
    entry.jira_sync_status = JiraSyncStatus.ERROR
    entry.jira_last_error = message[:500]


async def push_worklog(session: AsyncSession, payload: dict[str, Any], job: Job) -> None:
    """Creates or updates the entry's worklog. The row lock makes retries never duplicate."""
    entry = await session.scalar(
        select(TimeEntry).where(TimeEntry.id == uuid.UUID(payload["entry_id"])).with_for_update()
    )
    # Edited or deleted since it was queued: the person sends it again after reviewing.
    if entry is None or entry.deleted_at or entry.jira_sync_status != JiraSyncStatus.QUEUED:
        return
    task = await jira_task(session, entry)
    if task is None or not task.external_key or entry.ended_at is None:
        entry.jira_sync_status = JiraSyncStatus.NONE
        return
    seconds = duration_seconds(entry)
    if seconds < MIN_WORKLOG_SECONDS:
        entry.jira_sync_status = JiraSyncStatus.SKIPPED
        return
    integration = await active_integration(session, entry.org_id, entry.user_id)
    if integration is None:
        _fail(entry, "Connect your Jira account to send this time")
        return

    client = _client(integration)
    key = task.external_key
    try:
        if entry.jira_worklog_id and entry.jira_issue_key == key:
            try:
                await client.update_worklog(
                    key,
                    entry.jira_worklog_id,
                    started=entry.started_at,
                    seconds=seconds,
                    comment=entry.description,
                )
            except JiraNotFound:
                entry.jira_worklog_id = None  # deleted in Jira: create it again below
        if not entry.jira_worklog_id or entry.jira_issue_key != key:
            if entry.jira_worklog_id and entry.jira_issue_key:
                # The entry moved to another issue: remove the old worklog first.
                with contextlib.suppress(JiraNotFound):
                    await client.delete_worklog(entry.jira_issue_key, entry.jira_worklog_id)
            entry.jira_worklog_id = await client.add_worklog(
                key, started=entry.started_at, seconds=seconds, comment=entry.description
            )
            entry.jira_issue_key = key
        entry.jira_sync_status = JiraSyncStatus.SYNCED
        entry.jira_synced_at = datetime.now(UTC)
        entry.jira_last_error = None
    except JiraRateLimited as exc:
        raise RetryLater(timedelta(seconds=max(exc.retry_after, 5)), exc.message) from exc
    except JiraAuthError:
        integration.status = IntegrationStatus.REAUTH_REQUIRED
        integration.last_error = "Jira rejected the saved token"
        _fail(entry, "Jira rejected your token: connect your account again")
    except JiraUnavailable as exc:
        if job.attempts < job.max_attempts:
            raise  # the runner retries with backoff
        _fail(entry, f"Jira did not answer: {exc.message}")
    except JiraNotFound:
        _fail(entry, f"{key} does not exist in Jira or you cannot see it")
    except JiraError as exc:
        _fail(entry, f"Jira refused the worklog: {exc.message}")
    finally:
        await client.aclose()
    logger.info(
        "worklog_pushed", entry_id=str(entry.id), status=entry.jira_sync_status.value, issue=key
    )


async def delete_worklog(session: AsyncSession, payload: dict[str, Any], job: Job) -> None:
    integration = await active_integration(
        session, uuid.UUID(payload["org_id"]), uuid.UUID(payload["user_id"])
    )
    if integration is None:
        logger.warning("worklog_not_deleted_no_connection", worklog_id=payload["worklog_id"])
        return
    client = _client(integration)
    try:
        await client.delete_worklog(payload["issue_key"], payload["worklog_id"])
    except JiraNotFound:
        pass  # already gone
    except JiraRateLimited as exc:
        raise RetryLater(timedelta(seconds=max(exc.retry_after, 5)), exc.message) from exc
    except JiraUnavailable:
        if job.attempts < job.max_attempts:
            raise
        logger.error("worklog_not_deleted", worklog_id=payload["worklog_id"])
        return
    except JiraError as exc:
        logger.error("worklog_not_deleted", worklog_id=payload["worklog_id"], error=exc.message)
        return
    finally:
        await client.aclose()

    entry = await session.get(TimeEntry, uuid.UUID(payload["entry_id"]))
    if entry is not None and entry.jira_worklog_id == payload["worklog_id"]:
        entry.jira_worklog_id = None
        entry.jira_issue_key = None
        entry.jira_synced_at = None


async def start_jira_issue(session: AsyncSession, payload: dict[str, Any], job: Job) -> None:
    """Moves an issue that is still "To do" to the workflow's first "in progress" status."""
    from app.services.jira import upsert_issue  # avoids importing the API layer at load

    org_id = uuid.UUID(payload["org_id"])
    integration = await active_integration(session, org_id, uuid.UUID(payload["user_id"]))
    if integration is None:
        return
    client = _client(integration)
    key = payload["issue_key"]
    try:
        issue = await client.get_issue(key)
        if issue.status_category != "new":
            return  # already started or done: never move it backwards
        transition = next(
            (t for t in await client.get_transitions(key) if t.to_category == "indeterminate"),
            None,
        )
        if transition is None:
            return
        await client.transition_issue(key, transition.id)
        await upsert_issue(session, org_id, await client.get_issue(key))
    except JiraRateLimited as exc:
        raise RetryLater(timedelta(seconds=max(exc.retry_after, 5)), exc.message) from exc
    except JiraUnavailable:
        if job.attempts < job.max_attempts:
            raise
    except JiraError as exc:
        logger.warning("issue_not_started", issue=key, error=exc.message)
    finally:
        await client.aclose()
