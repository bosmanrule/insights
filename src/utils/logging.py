"""Logging helpers.

Centralizes log configuration so every module obtains a consistently-formatted
logger via :func:`get_logger`.
"""

from __future__ import annotations

import logging
import sys
from functools import lru_cache

from src.config import get_settings


@lru_cache(maxsize=1)
def _configure_root() -> None:
    """Configure the root logger once per process."""
    settings = get_settings()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s %(levelname)-7s %(name)s :: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )
    )
    root = logging.getLogger()
    # Avoid duplicate handlers if reloaded (Streamlit hot-reload, pytest).
    if not any(isinstance(h, logging.StreamHandler) for h in root.handlers):
        root.addHandler(handler)
    root.setLevel(settings.log_level.upper())


def get_logger(name: str) -> logging.Logger:
    """Return a configured child logger."""
    _configure_root()
    return logging.getLogger(name)
