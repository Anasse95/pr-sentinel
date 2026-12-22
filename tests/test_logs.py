"""Tests for the structured logging setup."""

import json
from collections.abc import Iterator
from typing import Any

import pytest
import structlog
from pydantic import SecretStr

from pr_sentinel.errors import ConfigurationError
from pr_sentinel.logs import configure_logging, get_logger

SECRET = "ghp_SuperSecretToken1234567890"
MASK = "**********"


@pytest.fixture(autouse=True)
def reset_structlog() -> Iterator[None]:
    yield
    structlog.reset_defaults()


def json_lines(captured: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in captured.splitlines() if line.strip()]


def test_json_output_has_standard_and_custom_fields(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=True)
    get_logger("test").info("review_started", repo="octo/x", number=12)

    [line] = json_lines(capsys.readouterr().err)
    assert line["event"] == "review_started"
    assert line["level"] == "info"
    assert line["repo"] == "octo/x"
    assert line["number"] == 12
    assert "timestamp" in line


def test_logs_go_to_stderr_not_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    # stdout is reserved for command output (the dry-run Markdown review).
    configure_logging("INFO", json_logs=True)
    get_logger().info("hello")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "hello" in captured.err


def test_console_output_is_key_value(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=False)
    get_logger().info("review_started", count=3)

    err = capsys.readouterr().err
    assert "review_started" in err
    assert "count=3" in err
    with pytest.raises(json.JSONDecodeError):
        json.loads(err)


def test_level_filters_lower_levels(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("WARNING", json_logs=True)
    log = get_logger()
    log.info("ignored")
    log.warning("kept")

    assert [line["event"] for line in json_lines(capsys.readouterr().err)] == ["kept"]


def test_secretstr_value_is_masked(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=True)
    get_logger().info("loaded", credential=SecretStr(SECRET))

    err = capsys.readouterr().err
    assert SECRET not in err
    assert json_lines(err)[0]["credential"] == MASK


@pytest.mark.parametrize(
    "key",
    [
        "token",
        "github_token",
        "webhook_secret",
        "Authorization",
        "password",
        "api_key",
        "GEMINI_API_KEY",
    ],
)
@pytest.mark.parametrize("json_logs", [True, False])
def test_sensitive_keys_are_masked(
    capsys: pytest.CaptureFixture[str], key: str, json_logs: bool
) -> None:
    configure_logging("INFO", json_logs=json_logs)
    get_logger().info("request", **{key: SECRET})

    err = capsys.readouterr().err
    assert SECRET not in err
    assert MASK in err


@pytest.mark.parametrize("key", ["max_tokens", "input_tokens", "secretary", "keyword"])
def test_lookalike_keys_are_not_masked(capsys: pytest.CaptureFixture[str], key: str) -> None:
    # Token counts from the LLM must stay readable.
    configure_logging("INFO", json_logs=True)
    get_logger().info("usage", **{key: 1234})

    assert json_lines(capsys.readouterr().err)[0][key] == 1234


def test_get_logger_name_and_bind(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=True)
    log = get_logger("pr_sentinel.pipeline").bind(repo="octo/x")
    log.info("step")

    [line] = json_lines(capsys.readouterr().err)
    assert line["logger"] == "pr_sentinel.pipeline"
    assert line["repo"] == "octo/x"


def test_configure_twice_does_not_duplicate(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=True)
    configure_logging("INFO", json_logs=True)
    get_logger().info("once")

    assert len(json_lines(capsys.readouterr().err)) == 1


def test_reconfigure_applies_new_level(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=True)
    log = get_logger()
    configure_logging("ERROR", json_logs=True)
    log.warning("dropped")
    log.error("kept")

    assert [line["event"] for line in json_lines(capsys.readouterr().err)] == ["kept"]


def test_unknown_level_raises_configuration_error() -> None:
    with pytest.raises(ConfigurationError, match="verbose"):
        configure_logging("verbose", json_logs=True)
