"""Keyset pagination: `?cursor=<opaque>&limit=50`, ordered by (sort column, id)."""

import base64
import json
import uuid
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Query
from pydantic import BaseModel
from sqlalchemy import Select, and_, or_
from sqlalchemy.orm import InstrumentedAttribute

from app.core.errors import ValidationFailed

MAX_LIMIT = 200

LimitQuery = Annotated[int, Query(ge=1, le=MAX_LIMIT)]
CursorQuery = Annotated[str | None, Query(max_length=500)]


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None


def encode_cursor(sort_value: Any, row_id: uuid.UUID) -> str:
    if hasattr(sort_value, "isoformat"):
        sort_value = sort_value.isoformat()
    raw = json.dumps([sort_value, str(row_id)], default=str)
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[Any, uuid.UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        sort_value, row_id = json.loads(base64.urlsafe_b64decode(padded))
        return sort_value, uuid.UUID(row_id)
    except (ValueError, TypeError) as exc:
        raise ValidationFailed("Invalid cursor") from exc


def paginate[S: Select[Any]](
    stmt: S,
    sort_column: InstrumentedAttribute[Any],
    id_column: InstrumentedAttribute[uuid.UUID],
    cursor: str | None,
    limit: int,
    *,
    descending: bool = False,
    parse: Callable[[Any], Any] | None = None,
) -> S:
    """Applies ordering, the cursor condition and limit + 1 (to detect a next page).

    `parse` turns the cursor's JSON value back into the column type (e.g. datetimes).
    """
    if cursor:
        sort_value, row_id = decode_cursor(cursor)
        if parse is not None:
            try:
                sort_value = parse(sort_value)
            except (ValueError, TypeError) as exc:
                raise ValidationFailed("Invalid cursor") from exc
        if descending:
            condition = or_(
                sort_column < sort_value, and_(sort_column == sort_value, id_column < row_id)
            )
        else:
            condition = or_(
                sort_column > sort_value, and_(sort_column == sort_value, id_column > row_id)
            )
        stmt = stmt.where(condition)
    if descending:
        return stmt.order_by(sort_column.desc(), id_column.desc()).limit(limit + 1)
    return stmt.order_by(sort_column, id_column).limit(limit + 1)


def split_page(rows: list[Any], limit: int, sort_attr: str) -> tuple[list[Any], str | None]:
    """Returns the rows of this page and the cursor of the next one (None on the last page)."""
    if len(rows) <= limit:
        return rows, None
    rows = rows[:limit]
    return rows, encode_cursor(getattr(rows[-1], sort_attr), rows[-1].id)
