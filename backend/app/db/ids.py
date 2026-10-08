import uuid

from uuid_utils.compat import uuid7


def new_id() -> uuid.UUID:
    """Time-ordered UUIDv7, same scheme the clients use for offline-created entities."""
    return uuid7()
