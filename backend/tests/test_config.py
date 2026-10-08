import pytest
from pydantic import ValidationError

from app.core.config import INSECURE_JWT_SECRET, Settings


def test_insecure_secret_allowed_in_local_mode() -> None:
    settings = Settings(app_mode="local", jwt_secret=INSECURE_JWT_SECRET)

    assert settings.jwt_secret == INSECURE_JWT_SECRET


@pytest.mark.parametrize("mode", ["lan", "tailscale", "vps"])
def test_insecure_secret_rejected_outside_local(mode: str) -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(app_mode=mode, jwt_secret=INSECURE_JWT_SECRET)  # type: ignore[arg-type]


def test_cors_origins_parsed_from_comma_separated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost/, http://192.168.1.10")
    monkeypatch.setenv("EXTENSION_ID", "abcdefghijklmnop")

    settings = Settings()

    assert settings.allowed_origins == [
        "http://localhost",
        "http://192.168.1.10",
        "chrome-extension://abcdefghijklmnop",
    ]


def test_short_secret_rejected_outside_local() -> None:
    with pytest.raises(ValidationError, match="at least 32"):
        Settings(app_mode="lan", jwt_secret="too-short")
