"""Encryption of third-party credentials (Jira tokens) with Fernet (AES-128-CBC + HMAC).

The key comes from ENCRYPTION_KEY. Rotating it: decrypt every `credentials_enc` with the old
key and re-encrypt with the new one (or ask people to reconnect Jira).
"""

import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import Settings
from app.core.errors import ServiceUnavailable


def _fernet(settings: Settings) -> Fernet:
    if not settings.encryption_key:
        raise ServiceUnavailable(
            "The server cannot store credentials: ENCRYPTION_KEY is not configured"
        )
    try:
        return Fernet(settings.encryption_key.encode())
    except ValueError as exc:
        raise ServiceUnavailable("ENCRYPTION_KEY is not a valid Fernet key") from exc


def encrypt_json(settings: Settings, data: dict[str, Any]) -> bytes:
    return _fernet(settings).encrypt(json.dumps(data).encode())


def decrypt_json(settings: Settings, token: bytes) -> dict[str, Any]:
    try:
        value: dict[str, Any] = json.loads(_fernet(settings).decrypt(token))
    except InvalidToken as exc:
        raise ServiceUnavailable(
            "Stored credentials cannot be decrypted (was ENCRYPTION_KEY changed?)"
        ) from exc
    return value
