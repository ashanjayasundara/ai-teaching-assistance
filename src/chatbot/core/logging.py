"""Logging configuration."""

import logging

_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"


def configure_logging(level: str = "INFO") -> None:
    """Configure the root logger for the application."""
    logging.basicConfig(level=level.upper(), format=_FORMAT, force=True)
    # Third-party libraries are chatty at INFO.
    for noisy in ("httpx", "httpcore", "qdrant_client"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
