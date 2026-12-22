"""Structured logging: key=value events on stderr, as JSON lines or readable console output.

Usage: call `configure_logging` once at startup, then `get_logger(__name__).info("event", k=v)`.
Secrets are masked before rendering: any `SecretStr`/`SecretBytes` value, and any value whose
key looks sensitive (`token`, `github_token`, `Authorization`, `GEMINI_API_KEY`, ...).
"""

import logging
import re
import sys

import structlog
from pydantic import SecretBytes, SecretStr
from structlog.typing import EventDict, FilteringBoundLogger, Processor, WrappedLogger

from pr_sentinel.errors import ConfigurationError

MASK = "**********"

# A key is sensitive if it is, or ends with, one of these words: `github_token` and
# `GEMINI_API_KEY` are masked, `max_tokens` and `keyword` are not.
_SENSITIVE_KEY = re.compile(
    r"(?:^|_)(?:token|secret|password|authorization|api_key)$", re.IGNORECASE
)

_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}


class _NamedPrintLogger(structlog.PrintLogger):
    """A PrintLogger that remembers the name given to `get_logger`."""

    def __init__(self, name: str | None) -> None:
        # Looked up at each call so redirected streams (tests, CLI) are honoured.
        super().__init__(file=sys.stderr)
        self.name = name


def _logger_factory(*args: str) -> _NamedPrintLogger:
    return _NamedPrintLogger(args[0] if args else None)


def _add_logger_name(logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    name = getattr(logger, "name", None)
    if name:
        event_dict.setdefault("logger", name)
    return event_dict


def _redact(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    for key, value in event_dict.items():
        if isinstance(value, SecretStr | SecretBytes) or _SENSITIVE_KEY.search(key):
            event_dict[key] = MASK
    return event_dict


def configure_logging(level: str, json_logs: bool) -> None:
    """Configure structlog for the whole process. Safe to call again: the last call wins."""
    try:
        threshold = _LEVELS[level.upper()]
    except KeyError:
        raise ConfigurationError(f"unknown log level: {level!r}") from None

    processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        _add_logger_name,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _redact,
    ]
    if json_logs:
        processors += [structlog.processors.format_exc_info, structlog.processors.JSONRenderer()]
    else:
        processors.append(structlog.dev.ConsoleRenderer(colors=False))

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(threshold),
        # stderr keeps stdout free for command output (the dry-run Markdown review).
        logger_factory=_logger_factory,
        # Not cached, so loggers created before a reconfiguration follow the new settings.
        cache_logger_on_first_use=False,
    )


def get_logger(name: str | None = None) -> FilteringBoundLogger:
    """A structured logger; `name` (usually `__name__`) is emitted as the `logger` field."""
    # The name goes to the logger factory (not into the context) so the returned proxy stays
    # lazy: a module-level `get_logger(__name__)` still follows a later `configure_logging`.
    logger: FilteringBoundLogger = structlog.get_logger(name) if name else structlog.get_logger()
    return logger
