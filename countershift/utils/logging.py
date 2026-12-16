"""Structured logging for the console (the CSV/SQL paths live in telemetry/logger.py).

WHY THIS EXISTS
    Headless sweeps produce a wall of output; a demo needs readable progress. One
    configured logger factory keeps all console output consistently formatted and
    lets us silence it in tests.

STATUS: STUB.
"""

from __future__ import annotations

import logging

_CONFIGURED = False


def get_logger(name: str, level: str = "INFO") -> logging.Logger:
    """Return a consistently formatted logger (configure once, then reuse).

    TODO(build): RichHandler if available, else StreamHandler with a compact format;
    keep timestamps off in headless mode so sweep logs diff cleanly.
    """
    global _CONFIGURED
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, str(level).upper(), logging.INFO))
    if not _CONFIGURED:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        root = logging.getLogger()
        root.handlers.clear()
        root.addHandler(handler)
        root.setLevel(logging.INFO)
        _CONFIGURED = True
    return logger


def set_level(level: str) -> None:
    logging.getLogger().setLevel(getattr(logging, str(level).upper(), logging.INFO))
