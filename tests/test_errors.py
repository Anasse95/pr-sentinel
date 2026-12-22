"""Tests for the error hierarchy."""

import pytest

from pr_sentinel.errors import (
    AgentError,
    ConfigurationError,
    DiffParseError,
    GitHubAPIError,
    ReviewError,
    SentinelError,
    WebhookError,
)


@pytest.mark.parametrize(
    "error",
    [ConfigurationError, DiffParseError, WebhookError, GitHubAPIError, AgentError, ReviewError],
)
def test_error_is_a_direct_sentinel_error(error: type[SentinelError]) -> None:
    assert error.__bases__ == (SentinelError,)
    with pytest.raises(SentinelError):
        raise error("boom")
