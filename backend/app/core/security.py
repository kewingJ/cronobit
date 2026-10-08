import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.errors import Unauthorized

JWT_ALGORITHM = "HS256"

_hasher = PasswordHasher()
# Verified when the email does not exist so both paths take the same time.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


@dataclass(frozen=True)
class AccessTokenClaims:
    user_id: uuid.UUID
    org_id: uuid.UUID | None


def create_access_token(
    user_id: uuid.UUID, org_id: uuid.UUID | None, *, secret: str, ttl: timedelta
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "org": str(org_id) if org_id else None,
        "iat": now,
        "exp": now + ttl,
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str, *, secret: str) -> AccessTokenClaims:
    try:
        payload = jwt.decode(
            token, secret, algorithms=[JWT_ALGORITHM], options={"require": ["sub", "exp"]}
        )
        org = payload.get("org")
        return AccessTokenClaims(
            user_id=uuid.UUID(payload["sub"]), org_id=uuid.UUID(org) if org else None
        )
    except (jwt.PyJWTError, ValueError) as exc:
        raise Unauthorized("Invalid or expired access token") from exc


def new_opaque_token(nbytes: int = 48) -> tuple[str, str]:
    """Returns (raw token for the client, SHA-256 hash stored in the database)."""
    raw = secrets.token_urlsafe(nbytes)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_refresh_token() -> tuple[str, str]:
    return new_opaque_token(48)


def hash_refresh_token(raw: str) -> str:
    return hash_token(raw)
