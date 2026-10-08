from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from app.integrations.jira.adf import adf_paragraph, jira_datetime


def test_adf_comment_is_a_document() -> None:
    assert adf_paragraph("Revisé el PR\n\nAjusté tests") == {
        "type": "doc",
        "version": 1,
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": "Revisé el PR"}]},
            {"type": "paragraph", "content": [{"type": "text", "text": "Ajusté tests"}]},
        ],
    }


def test_adf_empty_comment() -> None:
    assert adf_paragraph("")["content"] == [{"type": "paragraph", "content": []}]


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (datetime(2026, 10, 6, 15, 15, 0, 123456, tzinfo=UTC), "2026-10-06T15:15:00.123+0000"),
        (
            datetime(2026, 10, 6, 9, 15, tzinfo=ZoneInfo("America/Managua")),
            "2026-10-06T09:15:00.000-0600",
        ),
        (
            datetime(2026, 7, 1, 9, 0, tzinfo=ZoneInfo("America/New_York")),
            "2026-07-01T09:00:00.000-0400",
        ),
    ],
)
def test_jira_datetime_format(moment: datetime, expected: str) -> None:
    assert jira_datetime(moment) == expected


def test_jira_datetime_requires_timezone() -> None:
    with pytest.raises(ValueError):
        jira_datetime(datetime(2026, 10, 6, 9, 0))
