from functools import lru_cache
from typing import Annotated, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

AppMode = Literal["local", "lan", "tailscale", "vps"]

# Value shipped in .env.example; refusing it outside local mode avoids insecure deployments.
INSECURE_JWT_SECRET = "change-me"  # noqa: S105
MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_mode: AppMode = "local"
    public_url: str = "http://localhost"
    database_url: str = "postgresql+asyncpg://cronobit:cronobit@localhost:5432/cronobit"
    jwt_secret: str = INSECURE_JWT_SECRET
    encryption_key: str = ""
    cors_origins: Annotated[list[str], NoDecode] = []
    extension_id: str = ""
    tz_default: str = "America/Managua"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    login_max_attempts: int = 5
    login_window_seconds: int = 60
    log_level: str = "INFO"
    log_json: bool = True
    # POST /auth/bootstrap creates the first owner. Off by default so a fresh server exposed
    # to the network cannot be claimed by someone else; setup.sh uses scripts.create_admin.
    bootstrap_api: bool = False

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def reject_insecure_secrets(self) -> "Settings":
        if self.app_mode != "local" and (
            self.jwt_secret == INSECURE_JWT_SECRET or len(self.jwt_secret) < MIN_SECRET_LENGTH
        ):
            raise ValueError(
                f"JWT_SECRET must be changed and have at least {MIN_SECRET_LENGTH} characters "
                "when APP_MODE is not 'local'"
            )
        return self

    @property
    def allowed_origins(self) -> list[str]:
        origins = list(self.cors_origins)
        if self.extension_id:
            origins.append(f"chrome-extension://{self.extension_id}")
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
