import uuid
from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import AwareDatetime, BaseModel, Field, model_validator

from app.models import EntrySource, JiraSyncStatus

Description = Annotated[str, Field(max_length=2000)]
TagIds = Annotated[list[uuid.UUID], Field(max_length=20)]


class EntryFields(BaseModel):
    description: Description = ""
    project_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    tag_ids: TagIds = []
    billable: bool = False


class StartIn(EntryFields):
    """Starts a timer. `id` is the client's UUIDv7 (offline + idempotency)."""

    id: uuid.UUID | None = None
    started_at: AwareDatetime | None = None
    source: EntrySource = EntrySource.WEB
    client_updated_at: AwareDatetime | None = None


class StopIn(BaseModel):
    ended_at: AwareDatetime | None = None
    client_updated_at: AwareDatetime | None = None


class EntryCreate(EntryFields):
    """A finished entry added by hand."""

    id: uuid.UUID | None = None
    started_at: AwareDatetime
    ended_at: AwareDatetime
    source: EntrySource = EntrySource.MANUAL
    client_updated_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.ended_at <= self.started_at:
            raise ValueError("ended_at must be after started_at")
        return self


class EntryPatch(BaseModel):
    description: Description | None = None
    project_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    tag_ids: TagIds | None = None
    billable: bool | None = None
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None
    client_updated_at: AwareDatetime | None = None


class TaskRef(BaseModel):
    """What the entry is about, so clients can show it without another request."""

    id: uuid.UUID
    title: str
    key: str | None
    url: str | None
    # Jira status name and category ("new", "indeterminate", "done") for Jira tasks.
    status: str | None = None
    status_category: str | None = None


class ProjectRef(BaseModel):
    id: uuid.UUID
    name: str
    color: str


class TimeEntryOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    project_id: uuid.UUID | None
    task_id: uuid.UUID | None
    task: TaskRef | None = None
    project: ProjectRef | None = None
    # Free text. With a task it is an optional note (sent as the Jira worklog comment).
    description: str
    started_at: datetime
    ended_at: datetime | None
    duration_seconds: int
    billable: bool
    source: EntrySource
    tag_ids: list[uuid.UUID]
    jira_sync_status: JiraSyncStatus
    jira_last_error: str | None
    client_updated_at: datetime
    updated_at: datetime


SyncOpType = Literal["start", "stop", "create", "update", "delete"]
SyncStatus = Literal["applied", "duplicate", "stale", "error"]


class SyncOp(BaseModel):
    op_id: uuid.UUID
    op: SyncOpType
    entity_id: uuid.UUID
    payload: dict[str, Any] = {}
    client_updated_at: AwareDatetime


class SyncBatchIn(BaseModel):
    ops: Annotated[list[SyncOp], Field(max_length=200)]


class SyncError(BaseModel):
    code: str
    message: str


class SyncResult(BaseModel):
    op_id: uuid.UUID
    status: SyncStatus
    entity: TimeEntryOut | None = None
    error: SyncError | None = None


class SyncBatchOut(BaseModel):
    results: list[SyncResult]
    current: TimeEntryOut | None
