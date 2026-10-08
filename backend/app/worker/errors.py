from datetime import timedelta


class RetryLater(Exception):
    """Raised by a job handler to retry after a specific delay (e.g. Jira's Retry-After)."""

    def __init__(self, delay: timedelta, reason: str) -> None:
        super().__init__(reason)
        self.delay = delay
