"""Expected failures. Anything else is a bug and is only caught at a process boundary."""


class SentinelError(Exception):
    """Base class for every expected failure of PR Sentinel."""


class ConfigurationError(SentinelError):
    """The settings are missing or invalid."""


class DiffParseError(SentinelError):
    """The diff does not follow the unified format."""


class WebhookError(SentinelError):
    """A webhook delivery is rejected (bad signature, unexpected payload)."""


class GitHubAPIError(SentinelError):
    """A call to the GitHub API failed."""


class AgentError(SentinelError):
    """An LLM agent failed, timed out or returned unusable output."""


class ReviewError(SentinelError):
    """A review could not be completed."""
