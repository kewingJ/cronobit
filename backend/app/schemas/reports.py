import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel

GroupBy = Literal["day", "project", "task", "user", "tag"]


class SummaryRow(BaseModel):
    key: str | None  # id (or date for "day"); None groups entries without project/task/tag
    label: str
    seconds: int
    entries: int
    color: str | None = None


class DayTotal(BaseModel):
    date: date
    seconds: int


class SummaryOut(BaseModel):
    from_date: date
    to_date: date
    tz: str
    group_by: GroupBy
    total_seconds: int
    rows: list[SummaryRow]
    days: list[DayTotal]


class ReportScope(BaseModel):
    user_id: uuid.UUID | None = None
    everyone: bool = False
    project_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    tag_id: uuid.UUID | None = None
