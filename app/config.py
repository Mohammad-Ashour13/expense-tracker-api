from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PLACEHOLDER_PREFIX = "change-me"
MIN_SECRET_KEY_LENGTH = 32
ONE_WEEK_IN_MINUTES = 60 * 24 * 7


class Settings(BaseSettings):
    """Application settings, read from environment variables (or a .env file).

    The app refuses to start when a required value is missing or weak.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secret_key: str = Field(min_length=MIN_SECRET_KEY_LENGTH)
    access_token_expire_minutes: int = Field(default=ONE_WEEK_IN_MINUTES, gt=0)

    # Comma-separated list. Only needed for Flutter *web*; mobile apps ignore CORS.
    cors_origins: str = ""

    # When set, /auth/register requires this code (protects a public server).
    invite_code: str | None = None

    rate_limit_enabled: bool = True
    rate_limit_default: str = "300/minute"
    rate_limit_auth: str = "30/minute"
    # Only enable when the API is reachable exclusively through Cloudflare,
    # otherwise clients could spoof the CF-Connecting-IP header.
    trust_cloudflare_headers: bool = False

    @field_validator("secret_key")
    @classmethod
    def reject_placeholder_secret(cls, value: str) -> str:
        if value.lower().startswith(PLACEHOLDER_PREFIX):
            raise ValueError("SECRET_KEY still has the placeholder value")
        return value

    @field_validator("invite_code")
    @classmethod
    def empty_invite_code_means_disabled(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
