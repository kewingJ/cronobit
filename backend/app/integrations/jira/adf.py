"""Helpers for Jira's formats: Atlassian Document Format comments and worklog timestamps."""

from datetime import datetime
from typing import Any


def adf_paragraph(text: str) -> dict[str, Any]:
    """A comment as an ADF document (Jira v3 rejects plain strings). One paragraph per line."""
    lines = [line for line in text.splitlines() if line.strip()] or [""]
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": line}] if line else []}
            for line in lines
        ],
    }


def jira_datetime(moment: datetime) -> str:
    """`yyyy-MM-dd'T'HH:mm:ss.SSSZ`: milliseconds and an offset without a colon (+0000, -0600)."""
    if moment.tzinfo is None:
        raise ValueError("Jira timestamps need a timezone-aware datetime")
    return (
        moment.strftime("%Y-%m-%dT%H:%M:%S.")
        + f"{moment.microsecond // 1000:03d}"
        + (moment.strftime("%z"))
    )
