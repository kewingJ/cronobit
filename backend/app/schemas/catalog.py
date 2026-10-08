import re
import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.models import TaskSource

HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _check_color(value: str) -> str:
    if not HEX_COLOR.match(value):
        raise ValueError("Color must be a hex value like #3A3DAF")
    return value.upper()


Color = Annotated[str, AfterValidator(_check_color)]
Name = Annotated[str, Field(min_length=1, max_length=200)]
JiraKey = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{0,49}$")]
Seconds = Annotated[int, Field(ge=0, le=10_000_000)]
Cents = Annotated[int, Field(ge=0, le=100_000_000)]


class ProjectIn(BaseModel):
    name: Name
    color: Color = "#3A3DAF"
    billable: bool = False
    estimate_seconds: Seconds | None = None
    hourly_rate_cents: Cents | None = None
    jira_project_key: JiraKey | None = None


class ProjectPatch(BaseModel):
    name: Name | None = None
    color: Color | None = None
    billable: bool | None = None
    estimate_seconds: Seconds | None = None
    hourly_rate_cents: Cents | None = None
    jira_project_key: JiraKey | None = None
    archived: bool | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    color: str
    billable: bool
    estimate_seconds: int | None
    hourly_rate_cents: int | None
    jira_project_key: str | None
    archived: bool
    created_at: datetime


class TaskIn(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=500)]
    project_id: uuid.UUID | None = None
    estimate_seconds: Seconds | None = None


class TaskPatch(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=500)] | None = None
    project_id: uuid.UUID | None = None
    estimate_seconds: Seconds | None = None
    archived: bool | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    project_id: uuid.UUID | None
    source: TaskSource
    status: str | None
    external_key: str | None
    external_url: str | None
    external_meta: dict[str, Any]
    estimate_seconds: int | None
    archived: bool
    updated_at: datetime


class TagIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
