"""Expected failures. Anything else is a bug and is only caught at a process boundary."""


class SentinelError(Exception):
    """Base class for every expected failure of PR Sentinel."""


class DiffParseError(SentinelError):
    """The diff does not follow the unified format."""
