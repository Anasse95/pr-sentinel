"""Runtime settings, read from `SENTINEL_*` environment variables and an optional `.env`.

Secrets are `SecretStr`: their repr, str and dumps show `**********`, and validation errors
never echo the raw input, so a misplaced token cannot leak through a log or a traceback.
"""

from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from pr_sentinel.errors import ConfigurationError

ENV_PREFIX = "SENTINEL_"

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=".env",
        env_file_encoding="utf-8",
        frozen=True,
        # The .env is shared with other tools (e.g. GEMINI_API_KEY): ignore what is not ours.
        extra="ignore",
        hide_input_in_errors=True,
    )

    # GitHub
    github_token: SecretStr
    webhook_secret: SecretStr | None = None
    github_api_url: str = "https://api.github.com"

    # Agents
    reviewer_model: str = Field(default="anthropic:claude-sonnet-5-5", min_length=1)
    verifier_model: str = Field(default="anthropic:claude-sonnet-5-5", min_length=1)
    agent_timeout_s: float = Field(default=120.0, gt=0)
    review_language: str = Field(default="fr", min_length=1)

    # Review limits
    max_diff_chars: int = Field(default=200_000, gt=0)
    max_comments: int = Field(default=20, gt=0)
    min_confidence: float = Field(default=0.7, ge=0, le=1)
    ignore_globs: tuple[str, ...] = (
        "*.lock",
        "package-lock.json",
        "pnpm-lock.yaml",
        "dist/**",
        "*.min.js",
    )
    dry_run: bool = False

    # Server and queue
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    worker_count: int = Field(default=2, ge=1)
    queue_size: int = Field(default=100, ge=1)

    # Logging
    log_level: LogLevel = "INFO"
    log_json: bool = True

    @field_validator("github_api_url")
    @classmethod
    def _check_api_url(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            raise ValueError("must be an http(s) URL")
        return value.rstrip("/")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load the settings once per process. Raises `ConfigurationError` if they are invalid."""
    try:
        return Settings()
    except ValidationError as exc:
        problems = "; ".join(
            f"{field} ({ENV_PREFIX}{field.upper()}): {error['msg']}"
            for error in exc.errors(include_url=False, include_input=False)
            for field in [".".join(str(part) for part in error["loc"])]
        )
        raise ConfigurationError(f"invalid configuration: {problems}") from exc
