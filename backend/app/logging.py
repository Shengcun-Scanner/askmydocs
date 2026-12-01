"""Structured JSON logging setup."""

import logging
import sys

# Why structlog? It emits machine-readable, context-rich logs that are easier
# to filter in production log tools than interpolated free-form strings.
import structlog


def configure_logging() -> None:
    """Configure standard-library and application logs as JSON."""
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO,
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
