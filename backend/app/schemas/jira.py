import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.models import IntegrationProvider, IntegrationStatus
from app.schemas.auth import Email
from app.schemas.catalog import TaskOut


class ConnectionIn(BaseModel):
    site_url: Annotated[str, Field(min_length=3, max_length=255)]
    email: Email
    api_token: Annotated[str, Field(min_length=10, max_length=500)]


class ConnectionOut(BaseModel):
    """Never includes the token."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: IntegrationProvider
    site_url: str
    account_id: str | None
    account_name: str | None
    status: IntegrationStatus
    last_error: str | None
    updated_at: datetime


class ImportOut(BaseModel):
    created: int
    updated: int
    tasks: list[TaskOut]


class PushIn(BaseModel):
    entry_ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=200)]


class PushOut(BaseModel):
    queued: int
    skipped: int


class TransitionOut(BaseModel):
    id: str
    name: str
    to_status: str
    to_category: str | None


class TransitionIn(BaseModel):
    transition_id: Annotated[str, Field(min_length=1, max_length=20)]
