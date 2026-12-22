"""Tests for the settings loaded from the environment and `.env`."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from pr_sentinel.config import Settings, get_settings
from pr_sentinel.errors import ConfigurationError, SentinelError

TOKEN = "ghp_SuperSecretToken1234567890"
WEBHOOK_SECRET = "whsec_AnotherVerySecretValue"

SetEnv = Callable[..., None]


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """No SENTINEL_* variable from the shell, no real `.env`, no cached settings."""
    for name in list(os.environ):
        if name.upper().startswith("SENTINEL_"):
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def set_env(monkeypatch: pytest.MonkeyPatch) -> SetEnv:
    """set_env(port="9000") sets SENTINEL_PORT=9000. The token is set unless overridden."""

    def _set(**values: str) -> None:
        values = {"github_token": TOKEN} | values
        for name, value in values.items():
            monkeypatch.setenv(f"SENTINEL_{name.upper()}", value)

    return _set


def write_dotenv(*lines: str) -> None:
    Path(".env").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --- Loading ----------------------------------------------------------------


def test_defaults_with_only_the_token(set_env: SetEnv) -> None:
    set_env()
    settings = Settings()

    assert settings.github_token.get_secret_value() == TOKEN
    assert settings.webhook_secret is None
    assert settings.github_api_url == "https://api.github.com"
    assert settings.reviewer_model == "anthropic:claude-sonnet-5-5"
    assert settings.verifier_model == "anthropic:claude-sonnet-5-5"
    assert settings.agent_timeout_s == 120.0
    assert settings.review_language == "fr"
    assert settings.max_diff_chars == 200_000
    assert settings.max_comments == 20
    assert settings.min_confidence == 0.7
    assert settings.ignore_globs == (
        "*.lock",
        "package-lock.json",
        "pnpm-lock.yaml",
        "dist/**",
        "*.min.js",
    )
    assert settings.dry_run is False
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.worker_count == 2
    assert settings.queue_size == 100
    assert settings.log_level == "INFO"
    assert settings.log_json is True


def test_token_is_required() -> None:
    with pytest.raises(ValidationError) as caught:
        Settings()
    assert [error["loc"] for error in caught.value.errors()] == [("github_token",)]


def test_unprefixed_variable_is_not_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)
    with pytest.raises(ValidationError):
        Settings()


def test_dotenv_is_read_and_real_env_wins(set_env: SetEnv) -> None:
    write_dotenv(f"SENTINEL_GITHUB_TOKEN={TOKEN}", "SENTINEL_PORT=9001", "SENTINEL_MAX_COMMENTS=5")
    set_env(github_token=TOKEN, port="9002")
    settings = Settings()

    assert settings.port == 9002
    assert settings.max_comments == 5


def test_dotenv_alone_is_enough() -> None:
    write_dotenv(f"SENTINEL_GITHUB_TOKEN={TOKEN}")
    assert Settings().github_token.get_secret_value() == TOKEN


def test_dotenv_with_foreign_variables_loads() -> None:
    write_dotenv(
        f"SENTINEL_GITHUB_TOKEN={TOKEN}",
        "GEMINI_API_KEY=not-ours",
        "SENTINEL_NOT_A_FIELD=whatever",
    )
    settings = Settings()

    assert settings.github_token.get_secret_value() == TOKEN
    assert not hasattr(settings, "gemini_api_key")
    assert not hasattr(settings, "not_a_field")


def test_values_are_coerced(set_env: SetEnv) -> None:
    set_env(
        port="9000",
        dry_run="true",
        agent_timeout_s="30.5",
        ignore_globs='["*.lock", "dist/**"]',
        log_json="false",
    )
    settings = Settings()

    assert settings.port == 9000
    assert settings.dry_run is True
    assert settings.agent_timeout_s == 30.5
    assert settings.ignore_globs == ("*.lock", "dist/**")
    assert settings.log_json is False


# --- Validation -------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("agent_timeout_s", "0"),
        ("agent_timeout_s", "-1"),
        ("min_confidence", "-0.1"),
        ("min_confidence", "1.1"),
        ("port", "0"),
        ("port", "65536"),
        ("worker_count", "0"),
        ("queue_size", "0"),
        ("max_comments", "0"),
        ("max_diff_chars", "0"),
        ("log_level", "verbose"),
        ("github_api_url", "ftp://api.github.com"),
        ("github_api_url", "not a url"),
    ],
)
def test_invalid_value_is_rejected(set_env: SetEnv, field: str, value: str) -> None:
    set_env(**{field: value})
    with pytest.raises(ValidationError) as caught:
        Settings()
    assert [error["loc"] for error in caught.value.errors()] == [(field,)]


@pytest.mark.parametrize("value", ["0", "1"])
def test_min_confidence_bounds_are_inclusive(set_env: SetEnv, value: str) -> None:
    set_env(min_confidence=value)
    assert Settings().min_confidence == float(value)


def test_api_url_trailing_slash_is_removed(set_env: SetEnv) -> None:
    set_env(github_api_url="https://ghe.example.com/api/v3/")
    assert Settings().github_api_url == "https://ghe.example.com/api/v3"


# --- Immutability and secrets -----------------------------------------------


def test_settings_are_frozen(set_env: SetEnv) -> None:
    set_env()
    settings = Settings()
    with pytest.raises(ValidationError, match="frozen"):
        setattr(settings, "port", 1)  # noqa: B010 - mypy rejects assigning a frozen field


def test_secrets_never_appear_in_repr_or_dumps(set_env: SetEnv) -> None:
    set_env(webhook_secret=WEBHOOK_SECRET)
    settings = Settings()

    for rendered in (
        repr(settings),
        str(settings),
        str(settings.model_dump()),
        settings.model_dump_json(),
    ):
        assert TOKEN not in rendered
        assert WEBHOOK_SECRET not in rendered


def test_secret_values_are_still_reachable(set_env: SetEnv) -> None:
    set_env(webhook_secret=WEBHOOK_SECRET)
    settings = Settings()

    assert settings.github_token.get_secret_value() == TOKEN
    assert isinstance(settings.webhook_secret, SecretStr)
    assert settings.webhook_secret.get_secret_value() == WEBHOOK_SECRET


def test_webhook_secret_is_optional(set_env: SetEnv) -> None:
    set_env()
    assert Settings().webhook_secret is None


def test_validation_error_never_shows_input_values(set_env: SetEnv) -> None:
    # The secret is pasted into the wrong variable: the error must not echo it.
    set_env(webhook_secret=WEBHOOK_SECRET, port=TOKEN, worker_count=WEBHOOK_SECRET)
    with pytest.raises(ValidationError) as caught:
        Settings()

    message = str(caught.value)
    assert TOKEN not in message
    assert WEBHOOK_SECRET not in message
    assert {error["loc"] for error in caught.value.errors()} == {("port",), ("worker_count",)}


# --- get_settings -----------------------------------------------------------


def test_get_settings_is_cached(set_env: SetEnv) -> None:
    set_env()
    first = get_settings()
    assert get_settings() is first

    get_settings.cache_clear()
    assert get_settings() is not first


def test_get_settings_raises_configuration_error(set_env: SetEnv) -> None:
    set_env(port=TOKEN)
    with pytest.raises(ConfigurationError) as caught:
        get_settings()

    assert isinstance(caught.value, SentinelError)
    assert TOKEN not in str(caught.value)


def test_get_settings_without_token_raises_configuration_error() -> None:
    with pytest.raises(ConfigurationError, match="github_token"):
        get_settings()
