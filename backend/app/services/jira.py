"""Jira through each member's own connection (ADR 0006). Credentials never leave the backend."""

import re
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.crypto import decrypt_json, encrypt_json
from app.core.errors import (
    Conflict,
    NotFound,
    TooManyRequests,
    UpstreamError,
    ValidationFailed,
)
from app.integrations.jira.base import (
    JiraAuthError,
    JiraClient,
    JiraError,
    JiraIssue,
    JiraNotFound,
    JiraRateLimited,
)
from app.integrations.jira.cloud_api_token import JiraCloudApiTokenClient, normalize_cloud_site
from app.models import (
    Integration,
    IntegrationAuth,
    IntegrationProvider,
    IntegrationStatus,
    Membership,
    Project,
    Task,
    TaskSource,
)
from app.schemas.catalog import TaskOut
from app.schemas.jira import (
    ConnectionIn,
    ConnectionOut,
    ImportOut,
    PushOut,
    TransitionOut,
)
from app.services import worklogs

MY_OPEN_ISSUES_JQL = "assignee = currentUser() AND statusCategory != Done ORDER BY updated DESC"
MAX_IMPORTED_ISSUES = 200
ISSUE_CACHE_TTL = timedelta(minutes=15)
ISSUE_KEY = re.compile(r"^[A-Z][A-Z0-9_]+-\d+$")


class JiraNotConnected(Conflict):
    code = "jira_not_connected"


class JiraReauthRequired(Conflict):
    code = "jira_reauth_required"


# Connections ------------------------------------------------------------------------------


async def _own_integration(session: AsyncSession, membership: Membership) -> Integration | None:
    return await session.scalar(
        select(Integration).where(
            Integration.org_id == membership.org_id,
            Integration.user_id == membership.user_id,
            Integration.provider == IntegrationProvider.JIRA_CLOUD,
        )
    )


def _client(settings: Settings, integration: Integration) -> JiraClient:
    credentials = decrypt_json(settings, integration.credentials_enc)
    return JiraCloudApiTokenClient(
        integration.site_url, credentials["email"], credentials["api_token"]
    )


def _as_domain_error(exc: JiraError) -> Exception:
    if isinstance(exc, JiraRateLimited):
        return TooManyRequests(
            "Jira is limiting requests; try again shortly",
            details={"retry_after": round(exc.retry_after)},
        )
    if isinstance(exc, JiraNotFound):
        return NotFound("Not found in Jira (or you cannot see it)")
    return UpstreamError(f"Jira error: {exc.message}")


async def connect(
    session: AsyncSession, settings: Settings, membership: Membership, data: ConnectionIn
) -> ConnectionOut:
    try:
        site = normalize_cloud_site(data.site_url)
    except ValueError as exc:
        raise ValidationFailed(str(exc), details={"field": "site_url"}) from exc

    client = JiraCloudApiTokenClient(site, data.email, data.api_token)
    try:
        user = await client.get_myself()
    except JiraAuthError as exc:
        raise ValidationFailed(
            "Jira rejected that email or API token", details={"field": "api_token"}
        ) from exc
    except JiraError as exc:
        raise _as_domain_error(exc) from exc
    finally:
        await client.aclose()

    integration = await _own_integration(session, membership)
    if integration is None:
        integration = Integration(
            org_id=membership.org_id,
            user_id=membership.user_id,
            provider=IntegrationProvider.JIRA_CLOUD,
            auth_type=IntegrationAuth.API_TOKEN,
            site_url=site,
            credentials_enc=b"",
        )
        session.add(integration)
    integration.site_url = site
    integration.credentials_enc = encrypt_json(
        settings, {"email": data.email, "api_token": data.api_token}
    )
    integration.account_id = user.account_id
    integration.account_name = user.display_name
    integration.status = IntegrationStatus.ACTIVE
    integration.last_error = None
    await session.commit()
    await session.refresh(integration)
    return ConnectionOut.model_validate(integration)


async def list_connections(session: AsyncSession, membership: Membership) -> list[ConnectionOut]:
    integration = await _own_integration(session, membership)
    return [ConnectionOut.model_validate(integration)] if integration else []


async def delete_connection(
    session: AsyncSession, membership: Membership, connection_id: uuid.UUID
) -> None:
    integration = await _own_integration(session, membership)
    if integration is None or integration.id != connection_id:
        raise NotFound("Connection not found")
    await session.delete(integration)
    await session.commit()


async def _with_client[T](
    session: AsyncSession,
    settings: Settings,
    membership: Membership,
    action: Callable[[JiraClient], Awaitable[T]],
) -> T:
    """Runs `action` with the member's client, recording auth failures on the connection."""
    integration = await _own_integration(session, membership)
    if integration is None:
        raise JiraNotConnected("Connect your Jira account first")
    client = _client(settings, integration)
    try:
        result = await action(client)
    except JiraAuthError as exc:
        integration.status = IntegrationStatus.REAUTH_REQUIRED
        integration.last_error = exc.message
        await session.commit()
        raise JiraReauthRequired(
            "Jira rejected your saved token; connect your account again"
        ) from exc
    except JiraError as exc:
        raise _as_domain_error(exc) from exc
    finally:
        await client.aclose()
    if integration.status != IntegrationStatus.ACTIVE:
        integration.status = IntegrationStatus.ACTIVE
        integration.last_error = None
    return result


async def test_connection(
    session: AsyncSession, settings: Settings, membership: Membership
) -> ConnectionOut:
    user = await _with_client(session, settings, membership, lambda client: client.get_myself())
    integration = await _own_integration(session, membership)
    assert integration is not None
    integration.account_name = user.display_name
    await session.commit()
    await session.refresh(integration)
    return ConnectionOut.model_validate(integration)


# Issues -> tasks --------------------------------------------------------------------------


async def _project_for(session: AsyncSession, org_id: uuid.UUID, issue: JiraIssue) -> Project:
    """Local project paired by Jira key; created automatically the first time."""
    project = await session.scalar(
        select(Project).where(
            Project.org_id == org_id, Project.jira_project_key == issue.project_key
        )
    )
    if project is not None:
        return project
    name = issue.project_name or issue.project_key
    taken = await session.scalar(
        select(Project.id).where(Project.org_id == org_id, Project.name == name)
    )
    if taken:
        name = f"{name} ({issue.project_key})"
    project = Project(org_id=org_id, name=name, jira_project_key=issue.project_key)
    session.add(project)
    await session.flush()
    return project


async def upsert_issue(
    session: AsyncSession, org_id: uuid.UUID, issue: JiraIssue
) -> tuple[Task, bool]:
    """Creates or refreshes the task for a Jira issue. Returns (task, created)."""
    project = await _project_for(session, org_id, issue)
    task = await session.scalar(
        select(Task).where(
            Task.org_id == org_id, Task.source == TaskSource.JIRA, Task.external_id == issue.id
        )
    )
    created = task is None
    if task is None:
        task = Task(org_id=org_id, source=TaskSource.JIRA, external_id=issue.id)
        session.add(task)
    task.title = issue.summary or issue.key
    task.external_key = issue.key
    task.external_url = issue.url
    task.status = issue.status
    task.project_id = project.id
    task.external_meta = {
        "issue_type": issue.issue_type,
        "status_category": issue.status_category,
        "project_name": issue.project_name,
    }
    await session.flush()
    return task, created


async def import_my_issues(
    session: AsyncSession, settings: Settings, membership: Membership
) -> ImportOut:
    async def fetch(client: JiraClient) -> list[JiraIssue]:
        issues: list[JiraIssue] = []
        token: str | None = None
        while len(issues) < MAX_IMPORTED_ISSUES:
            page = await client.search_issues(MY_OPEN_ISSUES_JQL, page_token=token)
            issues.extend(page.issues)
            token = page.next_page_token
            if not token or not page.issues:
                break
        return issues[:MAX_IMPORTED_ISSUES]

    issues = await _with_client(session, settings, membership, fetch)
    created = updated = 0
    tasks: list[Task] = []
    for issue in issues:
        task, is_new = await upsert_issue(session, membership.org_id, issue)
        created += is_new
        updated += not is_new
        tasks.append(task)
    await session.commit()
    for task in tasks:
        await session.refresh(task)
    return ImportOut(
        created=created, updated=updated, tasks=[TaskOut.model_validate(t) for t in tasks]
    )


async def resolve_issue(
    session: AsyncSession, settings: Settings, membership: Membership, key: str
) -> TaskOut:
    """The task for an issue key, refreshed from Jira at most every 15 minutes."""
    key = key.strip().upper()
    if not ISSUE_KEY.match(key):
        raise ValidationFailed("That is not a Jira issue key (e.g. PAY-482)")
    cached = await session.scalar(
        select(Task).where(
            Task.org_id == membership.org_id,
            Task.source == TaskSource.JIRA,
            Task.external_key == key,
        )
    )
    if cached is not None and cached.updated_at > datetime.now(UTC) - ISSUE_CACHE_TTL:
        return TaskOut.model_validate(cached)

    issue = await _with_client(session, settings, membership, lambda client: client.get_issue(key))
    task, _ = await upsert_issue(session, membership.org_id, issue)
    await session.commit()
    await session.refresh(task)
    return TaskOut.model_validate(task)


# Worklogs and workflow ----------------------------------------------------------------------


async def push(
    session: AsyncSession, membership: Membership, entry_ids: list[uuid.UUID]
) -> PushOut:
    """Queues worklogs for the person's reviewed entries (sent by the worker)."""
    if await worklogs.active_integration(session, membership.org_id, membership.user_id) is None:
        raise JiraNotConnected("Connect your Jira account first")
    queued, skipped = await worklogs.queue_push(session, membership, entry_ids)
    await session.commit()
    return PushOut(queued=queued, skipped=skipped)


async def list_transitions(
    session: AsyncSession, settings: Settings, membership: Membership, key: str
) -> list[TransitionOut]:
    """The statuses this issue can move to now, according to its own Jira workflow."""
    transitions = await _with_client(
        session, settings, membership, lambda client: client.get_transitions(key.upper())
    )
    return [
        TransitionOut(id=t.id, name=t.name, to_status=t.to_status, to_category=t.to_category)
        for t in transitions
    ]


async def transition_issue(
    session: AsyncSession,
    settings: Settings,
    membership: Membership,
    key: str,
    transition_id: str,
) -> TaskOut:
    key = key.upper()

    async def move(client: JiraClient) -> JiraIssue:
        await client.transition_issue(key, transition_id)
        return await client.get_issue(key)

    issue = await _with_client(session, settings, membership, move)
    task, _ = await upsert_issue(session, membership.org_id, issue)
    await session.commit()
    await session.refresh(task)
    return TaskOut.model_validate(task)
